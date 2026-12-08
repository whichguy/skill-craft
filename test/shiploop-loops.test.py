#!/usr/bin/env python3
"""Hermetic tests for ``shiploop_loops``: the Until Loop every inner stage runs (owner decision 2026-10-10).

ShipLoop writes each inner action's loop contract on entry, prints the loop block in the packet (RUN the Until Loop
with the literal start command first, then the argument between two marker lines, then the result) and, before it
accepts the result, checks the runtime's receipt against the contract rebuilt from state.
The contract tests feed the contract to the real bundled runtime (its own schema validator and its ``start``); the
terminal tests run the real runtime to the state they need; the navigator tests submit through the real gate.
"""
from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import state_home

state_home.isolate()

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/shiploop/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shiploop_inner_fixture as fx  # noqa: E402
import shiploop_loop_support as support  # noqa: E402
from shiploop_packet_view import callback_argv, callback_result_path  # noqa: E402
import shiploop_item_scope as item_scope  # noqa: E402
import shiploop_loops as loops  # noqa: E402
import shiploop_navigator as nav  # noqa: E402
import shiploop_prompts as prompts  # noqa: E402
import shiploop_stage_spec as stage_spec  # noqa: E402
import shiploop_store as store  # noqa: E402

TRIVIAL = {"classification": "trivial", "exit_assessment": "satisfied", "continuation_assessment": "allowed",
           "evidence": "Synthetic iteration; no semantic claim.", "handoff": "Synthetic fixture; nothing remains."}
MATERIAL = dict(TRIVIAL, classification="non-trivial", exit_assessment="unsatisfied")
BLOCKED = dict(MATERIAL, continuation_assessment="blocked")
CANCELLED = dict(MATERIAL, continuation_assessment="cancelled")
# What a blocked result waits on (run-insights plan N5): the Until Loop runtime is an outside service, so these tests
# block on a service wait, whose read-only check says when it is back.
SERVICE_WAIT = {"kind": "service", "service": "the Until Loop runtime", "check": "true",
                "no_default": "The loop cannot run without its runtime, and nothing else in this stage can proceed."}


# The slash command for the loop, as a regular expression: "/until-loop" that is not the start of a path segment
# (the runtime the start command runs lives in `.../runtime/until-loop/scripts/`).
SLASH_FORM = r"/until-loop(?![\w/.-])"


def _runtime_module():
    """The bundled runtime script itself, for its own contract validator."""
    cli = Path(loops.runtime({})["runtime_cli"])
    spec = importlib.util.spec_from_file_location("until_loop_runtime_under_test", cli)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Synthetic(unittest.TestCase):
    """A run directory and a state built by hand: one item W1 whose accepted step plan has two steps."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="shiploop-loops-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.repo, self.root = base / "repo", base / "run"
        self.repo.mkdir()
        (self.root / "loops").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.cli = loops.runtime(self.state_for("document"))["runtime_cli"]

    def state_for(self, stage: str, title: str = "Add parser") -> dict:
        if stage in loops.PRELUDE_STAGES:
            return {
                "repo": str(self.repo), "prompt": "Build a parser for the thing", "run_id": "run-abc123",
                "stage": stage, "action": {"id": "A-" + stage}, "improve_skill": "", "delegation": "inline",
                "work_items": [{"id": "W1", "title": title}], "work_index": 0, "inner_loops": {},
                "history": [], "accepted": {},
            }
        return {
            "repo": str(self.repo), "prompt": "Build a parser for the thing", "run_id": "run-abc123",
            "stage": "inner-loop", "work_index": 0, "improve_skill": "", "delegation": "inline",
            "work_items": [{"id": "W1", "title": title}],
            "inner_loops": {"W1": {"stage": stage, "action": {"id": "A-" + stage}}},
            "history": [{"stage": "step-plan", "workitem": "W1", "action": "A-sp", "outcome": "done"}],
            "accepted": {"A-sp": {"outcome": "done", "steps": [
                {"id": "S1", "task": "t", "paths": ["src/a.py", "src/b.py"], "criteria": ["C1"]},
                {"id": "S2", "task": "t2", "paths": ["src/c.py"], "criteria": ["C1"]}]}},
        }

    def write(self, state: dict) -> dict:
        writes = loops.contract_writes(self.root, state)
        for relative, text in writes.items():
            (self.root / relative).parent.mkdir(parents=True, exist_ok=True)
            (self.root / relative).write_text(text)
        return writes

    def runtime(self, args: list, stdin: str) -> dict:
        done = subprocess.run([sys.executable, self.cli, *args], input=stdin, text=True, capture_output=True,
                              timeout=60)
        return json.loads(done.stdout)

    def start(self, stage: str) -> tuple[dict, Path]:
        """Write the stage's contract and start it under the real runtime; returns (state, receipt)."""
        state = self.state_for(stage)
        writes = self.write(state)
        receipt = loops.receipt_path(self.root, "A-" + stage)
        packet = self.runtime(["start", "--receipt", str(receipt)], writes[loops.contract_path("A-" + stage)])
        self.assertEqual(packet["status"], "active", packet)
        return state, receipt

    def report(self, receipt: Path, *reports: dict) -> dict:
        packet = json.loads(receipt.read_text())
        for report in reports:
            packet = self.runtime(packet["done_argv"][2:], json.dumps(report))
        return packet

    def refused(self, state: dict, result: dict, message: str) -> None:
        with self.assertRaisesRegex(loops.LoopError, message):
            loops.check_terminal(self.root, state, result)


class ContractTests(Synthetic):
    def test_growing_contracts_and_reports_round_trip_without_truncation(self):
        """Exercise content growth, not a byte budget that changes with checkout and temporary paths."""
        for case_count in (1, 1000):
            with self.subTest(case_count=case_count):
                state = self.state_for("test")
                command = "python3 -m unittest " + " ".join(f"tests.test_case_{n}" for n in range(case_count))
                state["accepted"]["A-sp"]["test_commands"] = [{"command": command, "suite": "focused"}]
                text = self.write(state)[loops.contract_path("A-test")]
                contract = json.loads(text)
                self.assertIn(command, contract["work"])
                # Separate receipts keep each sample a fresh runtime invocation. Commands are instructions only.
                receipt = self.root / "loops" / f"content-{case_count}.json"
                packet = self.runtime(["start", "--receipt", str(receipt)], text)
                self.assertEqual(packet["status"], "active", packet)
                stored = json.loads(receipt.read_text())
                self.assertEqual(_runtime_module()._stdout_packet(stored), packet)
                self.assertEqual(stored["work"], contract["work"])
                self.assertEqual(stored["context"], contract["context"])
                report = dict(TRIVIAL,
                              evidence="\n".join(f"Case {n}: synthetic evidence — café." for n in range(case_count)),
                              handoff="\n".join(f"Case {n}: retain this finding — 日本語." for n in range(case_count)))
                terminal = self.report(receipt, report)
                self.assertEqual(terminal["status"], "complete", terminal)
                stored_terminal = json.loads(receipt.read_text())
                self.assertEqual(stored_terminal["last_report"], report)
                self.assertEqual(_runtime_module()._stdout_packet(stored_terminal), terminal)

    def test_every_inner_stage_contract_is_in_the_runtime_schema_and_the_runtime_starts_from_it(self):
        validate = _runtime_module()._validate_contract
        self.assertEqual(set(loops.STAGES), set(loops.PRELUDE_STAGES) | set(stage_spec.INNER))
        for stage in loops.STAGES:
            with self.subTest(stage=stage):
                state, action = self.state_for(stage), "A-" + stage
                writes = self.write(state)
                value = loops.contract(self.root, state, action)
                # The runtime's own validator returns the contract unchanged: no field added, dropped or normalised.
                # The 0.8.0 runtime normalizes a contract without exit checks to an empty list; nothing else changes.
                self.assertEqual(validate(json.loads(json.dumps(value)), input_contract=True), {**value, "exit_checks": []})
                self.assertEqual(json.loads(writes[loops.contract_path(action)]), value)
                self.assertEqual(loops.contract(self.root, state, action), value, "not deterministic")
                # Verify's review loop, the one stage that needed a trivial review, is retired (design T §9.1 2b-4c).
                self.assertEqual(value["required_trivial_reviews"], 0)
                # an implement step's first condition ends with the criteria assigned to it (fix plan T11)
                scope = loops.current_step(state, "W1") if stage == "implement" else None
                self.assertEqual(value["exit_condition"], loops.exit_condition(stage, scope))
                self.assertEqual(value["exit_condition"].splitlines(),
                                 [f"{n}. {c}" for n, c in enumerate(loops.worded_stage(stage, scope).done_when, 1)])
                self.assertTrue(value["repeat_condition"].startswith("Repeat while "))
                self.assertIn("there is no iteration limit", value["repeat_condition"])
                self.assertNotIn("Build a parser", json.dumps(value), "the request text leaked into the contract")
                self.assertIn(str(self.root / "state.md"), value["context"]["request"])
                self.assertEqual(set(writes), {loops.contract_path(action)})  # no rubric file: it was verify's
                receipt = loops.receipt_path(self.root, action)
                packet = self.runtime(["start", "--receipt", str(receipt)], writes[loops.contract_path(action)])
                self.assertEqual(packet["status"], "active", packet)
                stored = json.loads(receipt.read_text())
                self.assertEqual(_runtime_module()._stdout_packet(stored), packet)
                self.assertEqual((stored["work"], stored["conditions"]["exit"], stored["conditions"]["repeat"],
                                  stored["context"]),
                                 (value["work"], value["exit_condition"], value["repeat_condition"],
                                  value["context"]))
                self.assertIn(loops.LOOP_OWNERSHIP, value["context"]["authority"])
                self.assertIn(loops.LOOP_OWNERSHIP, stored["context"]["authority"])
                self.assertEqual(stored["status"], "active")

    def test_the_ask_agent_implement_contract_names_one_step_as_the_inline_one_does_and_the_runtime_starts_from_it(self):
        """Design T §9.1 2c-1: the ask-agent route issues one implement action per step, so its contract is the inline
        route's, byte for byte, in the runtime's own schema."""
        validate = _runtime_module()._validate_contract
        inline = self.state_for("implement")
        state = dict(inline, delegation="ask-agent")
        writes = self.write(state)
        value = loops.contract(self.root, state, "A-implement")
        # The runtime normalises the optional list a stage loop does not write (exit_checks): it comes back empty.
        self.assertEqual(validate(json.loads(json.dumps(value)), input_contract=True), {**value, "exit_checks": []})
        self.assertEqual(value, loops.contract(self.root, inline, "A-implement"))
        self.assertEqual(len(value["exit_condition"].splitlines()), len(stage_spec.stage("implement").done_when))
        self.assertTrue(value["exit_condition"].startswith("1. " + stage_spec.stage("implement").done_when[0]))
        self.assertNotIn("S1 to S2", json.dumps(value))
        receipt = loops.receipt_path(self.root, "A-implement")
        packet = self.runtime(["start", "--receipt", str(receipt)], writes[loops.contract_path("A-implement")])
        self.assertEqual((packet["status"], packet["conditions"]["exit"]), ("active", value["exit_condition"]))

    def test_the_step_contract_binds_its_anchors_and_rebuilds_the_same_after_the_living_files_change(self):
        """T12: the inline step's Work names its criteria, the R-<n> they name and the item's AD-<n>; the contract rebuilt
        at complete equals the one written at entry, though the step edited HOME/spec.md in between (the anchors are
        read from state, never from the living files)."""
        state = self.state_for("implement")
        state["accepted"]["A-sp"].update(criteria=[{"id": "C1", "text": "The header is read as R-2 states."}],
                                         follows=["R-1", "AD-3"])
        written = json.loads(self.write(state)[loops.contract_path("A-implement")])
        home = self.repo / "docs" / "shiploop"
        home.mkdir(parents=True)
        (home / "spec.md").write_text("# Spec\n\n- R-2: the header, edited by the step.\n- R-9: new.\n")
        self.assertEqual(loops.contract(self.root, state, "A-implement"), written)
        for token in ("step S1", "C1", "R-2", "AD-3",
                      "until each criterion assigned to this step is satisfied and none of the others is broken"):
            self.assertIn(token, written["work"])
        self.assertNotRegex(written["work"], r"\bR-1\b")   # a criterion names R-2, so the item's R-1 is not this step's

    def test_the_ask_agent_work_sentence_is_the_steps_and_its_repeat_rule_is_the_steps(self):
        """Design T §9.1 2c-1: one Work and one repeat rule for implement on every route (before, the ask-agent route kept
        the whole-plan sentence word for word, since its chain ran the steps)."""
        state = dict(self.state_for("implement"), delegation="ask-agent")
        value = loops.contract(self.root, state, "A-implement")
        self.assertTrue(value["work"].startswith("Implement all of step S1 of this item's plan"))
        self.assertIn("Do duty items 1-7 of " + str(self.root) + "/packets/A-implement.md. Write no tests and start no "
                      "later step.", value["work"])
        self.assertIs(loops.WORK["implement"], loops.WORK_STEP)
        self.assertEqual(value["repeat_condition"], loops.REPEAT["implement"])
        self.assertIs(loops.REPEAT["implement"], loops.REPEAT_STEP)

    def test_the_repeat_texts_route_a_person_or_a_service_to_blocked_and_an_unachievable_plan_to_send_back(self):
        """Run-insights plan N5 (E3): when no further iteration helps, blocked is only for a person's or a service's action
        (access, authority, a decision) and send-back is for a plan proven unachievable as planned; the retired outcome
        names appear in no repeat text."""
        for name, text in (("REPEAT_STEP", loops.REPEAT_STEP), ("REPEAT[implement]", loops.REPEAT["implement"])):
            with self.subTest(text=name):
                flat = " ".join(text.split())
                self.assertIn("blocked when a person or an outside service must act (access, authority, a decision)", flat)
                self.assertIn("send-back", flat)
                self.assertIn("unachievable as planned", flat)
        for name, text in {**loops.REPEAT, "REPEAT_STEP": loops.REPEAT_STEP}.items():
            with self.subTest(retired_in=name):
                for retired in ("revise", "replan"):
                    self.assertNotIn(retired, text)

    def test_the_loop_rules_of_document_and_step_plan_allow_the_stops_their_duties_name(self):
        """Design of 2026-11-22: a send-back or a blocked result needs a stopped loop's receipt.  Document's rule allowed a
        stop only for a behaviour that cannot be observed, so the send-backs its duties 3 and 7 name had no loop to end;
        step-plan's allowed one only for an item the plan no longer requires, against its duty 10's frozen-case exit."""
        for stage, stop in (
                ("document", " Stop blocked only when a behaviour cannot be observed here (name it), or when a "
                             "requirement, the step plan or a criterion is wrong (the stage then reports send-back). "),
                ("step-plan", " Stop blocked only when the plan no longer requires the item, or when a done step's "
                              "accepted case proves a clause this plan must rewrite. ")):
            with self.subTest(stage=stage):
                text = loops.REPEAT[stage]
                self.assertIn(stop, text)
                self.assertIn(" there is no iteration limit", text)
                self.assertTrue(text.endswith(loops._NEVER_CANCEL))

    def test_implement_contract_names_the_current_step_and_the_items_paths_with_no_step_fence(self):
        """The inline step's scope is its assigned criteria within the item's declared paths (implement-step fix plan
        D3: no step path fence), and its Work names the step."""
        state = self.state_for("implement")
        state["accepted"]["A-sp"]["paths"] = ["src/a.py", "src/b.py", "src/c.py"]
        value = loops.contract(self.root, state, "A-implement")
        self.assertIn("step S1", value["work"])
        self.assertIn("Step S1 of work item W1: its assigned criteria, within the item's declared paths (src/a.py, "
                      "src/b.py, src/c.py)", value["context"]["scope"])
        self.assertNotIn("only its paths", value["context"]["scope"])
        state = self.state_for("implement")
        # A built step is an accepted implement done (every history row has its accepted result): the one count every
        # step cursor reads (planning_revision.built_steps).
        state["history"].append({"stage": "implement", "workitem": "W1", "action": "A-i1", "outcome": "done"})
        state["accepted"]["A-i1"] = {"outcome": "done", "summary": "Built S1."}
        self.assertIn("step S2", loops.contract(self.root, state, "A-implement")["work"])
        state["history"].append({"stage": "implement", "workitem": "W1", "action": "A-i2", "outcome": "done"})
        state["accepted"]["A-i2"] = {"outcome": "done", "summary": "Built S2."}
        with self.assertRaisesRegex(loops.LoopError, "no implement step left"):
            loops.contract(self.root, state, "A-implement")

    def test_document_scope_admits_every_file_the_item_commit_takes_and_no_undeclared_code(self):
        """The document loop may edit what ``item_scope.commit_scope`` commits after it: the declared paths, changed
        documentation files and docs/shiploop/. A scope of only the declared paths and docs/shiploop/ kept a Codex Terra
        pilot's README unchanged and put its API reference in docs/shiploop/ (document-stage journal L3)."""
        state = self.state_for("document")
        state["accepted"]["A-sp"]["paths"] = ["src/a.py", "src/b.py", "src/c.py"]
        scope = loops.contract(self.root, state, "A-document")["context"]["scope"]
        listed = re.search(r"documentation files this step's change affects \(([^)]*)\)", scope)
        self.assertIsNotNone(listed, scope)
        globs = listed.group(1).split(", ")
        self.assertEqual(globs, list(loops.DOC_FILES))
        self.assertEqual(globs, item_scope._catalog()["classes"]["docs"])
        declared = item_scope.declared(state, "W1")
        changed = ["src/a.py", "README.md", "docs/api.md", "docs/guide/setup.rst", "CHANGELOG.md", "LICENSE",
                   "pkg/README.md", "docs/shiploop/spec.md", "src/undeclared.py"]
        committed, left = item_scope.commit_scope(changed, declared)
        self.assertEqual(left, ["src/undeclared.py"])
        for path in committed:
            with self.subTest(path=path):
                self.assertTrue(path in declared or path.startswith("docs/shiploop/")
                                or any(item_scope._matches(path, glob) for glob in globs), (path, globs))
        self.assertFalse(any(item_scope._matches("src/undeclared.py", glob) for glob in globs))
        self.assertIn("the paths its accepted step plan declares", scope)
        self.assertIn("never in docs/shiploop/", scope)

    def test_no_contract_resource_or_scope_names_a_feature_folder_test_strategy_or_test_spec(self):
        """Consumer contract 4b: the engine's part of every inner contract (scope and resources) names only the living files.

        The work texts are the inner-loop session's packet text (``WORK``); they move with its renderer swap."""
        for stage in stage_spec.INNER:
            with self.subTest(stage=stage):
                value = loops.contract(self.root, self.state_for(stage), "A-" + stage)
                engine = json.dumps({"scope": value["context"]["scope"], "resources": value["context"]["resources"]})
                for removed in ("/features/", "test-strategy", "/test-spec.md", "test spec", "feature plan"):
                    self.assertNotIn(removed, engine)

    def test_resources_are_packet_pass_log_three_living_files_and_step_plan(self):
        home = self.repo / "docs" / "shiploop"
        for stage in stage_spec.INNER:
            with self.subTest(stage=stage):
                resources = loops.contract(self.root, self.state_for(stage), "A-" + stage)["context"]["resources"]
                self.assertEqual([row["locator"] for row in resources[:6]], [
                    str(self.root / "packets" / ("A-" + stage + ".md")), str(self.root / "notes" / ("A-" + stage + ".md")),
                    str(home / "spec.md"), str(home / "architecture.md"), str(home / "environment.md"),
                    str(self.root / "results" / "A-sp.md")])
                self.assertEqual(len(resources), 6)

    def test_a_contract_is_only_for_the_current_inner_action(self):
        with self.assertRaisesRegex(loops.LoopError, "not the current inner action"):
            loops.contract(self.root, self.state_for("test"), "A-other")
        self.assertEqual(loops.contract_writes(self.root, {"stage": "spec"}), {})

    def test_step_plan_contract_allows_isolated_experiments_and_corrects_environment(self):
        """step-plan's Until Loop contract allows RUN/experiments/ and RUN/scratch/ while protecting product files,
        and its environment text does not falsely refer to an already accepted step plan."""
        state = self.state_for("step-plan")
        state["stage"] = "inner-loop"
        state["inner_loops"] = {"W1": {"stage": "step-plan", "action": {"id": "A-sp"}}}
        state["history"] = []
        state["accepted"] = {}
        value = loops.contract(self.root, state, "A-sp")
        scope = value["context"]["scope"]
        env = value["context"]["environment"]
        self.assertIn(str(self.root / "experiments"), scope)
        self.assertIn(str(self.root / "scratch"), scope)
        self.assertIn("Change no product file", scope)
        self.assertIn(str(self.root / "experiments"), value["work"])
        self.assertNotIn("accepted step plan", env)
        self.assertIn(str(self.root / "experiments"), env)


class InvokeLinesTests(Synthetic):
    """The block says what to run, with what argument, and what the result is (owner, 2026-10-16; one start route on
    every host, plan 6.3): a cleared model acts on it without opening any card or naming any tool."""

    def block(self, state: dict, stage: str | None = None) -> support.LoopBlock:
        return support.LoopBlock("\n".join(loops.invoke_lines(self.root, state)))

    def test_emitted_start_owns_state_in_existing_loops_from_foreign_cwd(self):
        """R19: qualify the actual shell launch, including spaces, before changing its formatter."""
        from unittest import mock

        self.root = self.root.parent / "run with spaces"
        (self.root / "loops").mkdir(parents=True)
        state = self.state_for("document")
        self.write(state)
        receipt = loops.receipt_path(self.root, "A-document")
        contract = self.root / loops.contract_path("A-document")
        before = sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*"))
        with mock.patch.object(subprocess, "run", side_effect=AssertionError("formatting executes a process")), \
                mock.patch.object(subprocess, "Popen", side_effect=AssertionError("formatting executes a process")), \
                mock.patch.object(Path, "mkdir", side_effect=AssertionError("formatting creates a directory")):
            block = self.block(state)
            absent = self.root / "not created" / "receipt.json"
            loops.start_command(loops.runtime(state), absent, contract)
        self.assertEqual(sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")), before)
        self.assertFalse(absent.parent.exists())
        with tempfile.TemporaryDirectory(prefix="foreign cwd ") as elsewhere:
            packet = block.run(Path(elsewhere))
        backing = Path(packet["state_file"])
        # Register only this launch's allocated file, with its inode, before the location assertion can fail.
        owned = backing.stat()

        def cleanup():
            if backing.exists() and backing.stat().st_ino == owned.st_ino and backing.stat().st_dev == owned.st_dev:
                backing.unlink()

        self.addCleanup(cleanup)
        self.assertEqual(packet["status"], "active")
        self.assertEqual(json.loads(receipt.read_text()), packet)
        self.assertEqual(backing.parent, receipt.parent, "live state must belong to the run's existing loops directory")

    def test_distinct_actions_and_runs_keep_independent_live_state(self):
        """Distinct receipts are isolated; this does not test concurrent starts on the same receipt."""
        packets = []
        for run, action in (("run", "A-document"), ("run", "A-document-2"), ("second run", "A-document")):
            self.root = self.repo.parent / run
            (self.root / "loops").mkdir(parents=True, exist_ok=True)
            state = self.state_for("document")
            state["inner_loops"]["W1"]["action"]["id"] = action
            self.write(state)
            packet = self.block(state).run(self.repo)
            packets.append(packet)
            self.assertEqual(Path(packet["state_file"]).parent, self.root / "loops")
        self.assertEqual(len({p["state_file"] for p in packets}), 3)
        self.assertEqual(len({p["receipt"] for p in packets}), 3)
        self.assertEqual(len({p["done_argv"][-1] for p in packets}), 3)
        before = {p["state_file"]: Path(p["state_file"]).read_bytes() for p in packets}
        receipts = {p["receipt"]: Path(p["receipt"]).read_bytes() for p in packets}
        crossed = [*packets[1]["done_argv"][:-1], packets[0]["done_argv"][-1]]
        refused = subprocess.run(crossed, input=json.dumps(TRIVIAL), text=True, capture_output=True, timeout=30)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("action token does not match", refused.stdout + refused.stderr)
        self.assertEqual({p: Path(p).read_bytes() for p in before}, before)
        self.assertEqual({p: Path(p).read_bytes() for p in receipts}, receipts)
        for index, report in enumerate((TRIVIAL, BLOCKED, TRIVIAL)):
            terminal = subprocess.run(packets[index]["done_argv"], input=json.dumps(report), text=True,
                                      capture_output=True, check=True, timeout=30)
            self.assertEqual(json.loads(terminal.stdout)["status"], "stopped" if index == 1 else "complete")
            self.assertFalse(Path(packets[index]["state_file"]).exists())
            self.assertEqual(json.loads(Path(packets[index]["receipt"]).read_text()), json.loads(terminal.stdout))
            for survivor in packets[index + 1:]:
                resumed = subprocess.run(survivor["next_argv"], text=True, capture_output=True, check=True, timeout=30)
                self.assertEqual(json.loads(resumed.stdout), survivor)
                self.assertEqual(Path(survivor["state_file"]).read_bytes(), before[survivor["state_file"]])

    def test_the_block_runs_the_loop_first_and_shows_the_argument_between_two_markers(self):
        for stage in stage_spec.INNER:
            state = self.state_for(stage)
            if stage == "implement":
                state["inner_loops"]["W1"]["action"]["id"] = "A-implement"
            with self.subTest(stage=stage):
                self.write(state)
                lines = loops.invoke_lines(self.root, state)
                value = loops.contract(self.root, state, "A-" + stage)
                contract_file = self.root / loops.contract_path("A-" + stage)
                receipt = loops.receipt_path(self.root, "A-" + stage)
                command = loops.start_command(loops.runtime(state), receipt, contract_file)
                self.assertTrue(loops.INVOKE_LINE.startswith("RUN the Until Loop now, once, before any work"))
                if stage not in loops.ARGUMENT_STAGES:
                    # Decision 20 (owner 2026-10-18): outside ARGUMENT_STAGES the packet prints no argument, only the
                    # Contract/Receipt line, because the loop's own packets state Work, Exit and Repeat each time.
                    self.assertEqual(lines, ["", loops.BLOCK_HEADING, loops.INVOKE_LINE, command,
                                             loops.NO_ARGUMENT_FOLLOW,
                                             "Contract: " + str(contract_file) + " · Receipt: " + str(receipt),
                                             loops.RESULT_LINE, " ".join(loops.LOOP_RULE.split())])
                    self.assertNotIn(loops.ARGUMENT_BEGIN, lines)
                    self.assertNotIn(loops.ARGUMENT_END, lines)
                    continue
                # (a) The RUN line, the literal start command and the follow line come first, in that order.
                self.assertEqual(lines[:5], ["", loops.BLOCK_HEADING, loops.INVOKE_LINE, command, loops.FOLLOW_LINE])
                # (b) Both marker lines, once, after the command, and between them exactly the five fields.
                self.assertEqual((lines.count(loops.ARGUMENT_BEGIN), lines.count(loops.ARGUMENT_END)), (1, 1))
                begin, end = lines.index(loops.ARGUMENT_BEGIN), lines.index(loops.ARGUMENT_END)
                self.assertEqual(begin, 5, "the argument follows the follow line directly")
                self.assertLess(begin, end)
                self.assertEqual(lines[begin + 1:end], [
                    *("Work: " + value["work"]).splitlines(), "Exit when ALL of these hold:",
                    *value["exit_condition"].splitlines(), value["repeat_condition"],
                    "Contract: " + str(contract_file), "Receipt: " + str(receipt)])
                labelled = [line for line in lines[begin + 1:end] if line.startswith(support.ARGUMENT_FIELDS)]
                self.assertEqual([next(label for label in support.ARGUMENT_FIELDS if line.startswith(label))
                                  for line in labelled], list(support.ARGUMENT_FIELDS))
                # (c) The result and the exit-evidence rule close the block, each once.
                self.assertEqual(lines[end + 1:], [loops.RESULT_LINE, " ".join(loops.LOOP_RULE.split())])
                self.assertNotIn("Argument:", lines)
                self.assertFalse([line for line in lines if line.startswith("    ")], "an indented argument line")
                self.assertFalse([line for line in lines if "ADAPTER.md" in line or line.startswith("How to invoke")])

    def test_the_block_names_one_start_route_and_no_tool(self):
        """The command is the only route: no line names the Skill tool, a skill of that name or the slash form, and
        the active-receipt clause and the exit-evidence sentence each appear once."""
        self.assertFalse(hasattr(loops, "HOST_LINE"), "the per-host line was removed")
        for stage in stage_spec.INNER:
            with self.subTest(stage=stage):
                state = self.state_for(stage)
                self.write(state)
                text = "\n".join(loops.invoke_lines(self.root, state))
                for forbidden in ("Skill tool", "skill until-loop", "Claude Code", "Any other host"):
                    self.assertNotIn(forbidden, text)
                # The slash form, not the runtime directory the start command runs (`.../until-loop/scripts/...`).
                self.assertIsNone(re.search(SLASH_FORM, text))
                self.assertEqual(text.count("a second start resets the loop"), 1)
                self.assertEqual(text.count("Call an exit condition satisfied only when a command or file shows it "
                                            "after your last edit."), 1)
                self.assertEqual(text.count(" start --receipt "), 1, "one start command")
        for needed in ("Receipt below already exists and is active", "run its next_argv instead"):
            self.assertIn(needed, loops.INVOKE_LINE)

    def test_the_packet_prints_the_literal_start_command_and_it_starts_the_loop(self):
        """The printed command is the one that starts the loop, on this action's own contract and receipt."""
        for stage in ("step-plan", "test", "document", "reflect-and-revise"):
            with self.subTest(stage=stage):
                state = self.state_for(stage)
                self.write(state)
                block = self.block(state)
                action = "A-" + stage
                contract_file, receipt = self.root / loops.contract_path(action), loops.receipt_path(self.root, action)
                expected = loops.start_command(loops.runtime(state), receipt, contract_file)
                self.assertEqual(block.command, expected)
                self.assertEqual(block.lines[1:3], [loops.INVOKE_LINE, expected], "the command is the RUN line's next line")
                words = shlex.split(block.command)
                self.assertEqual(words[:2][0], "python3")
                self.assertTrue(words[1].endswith("until-loop/scripts/until_loop_ephemeral.py"))
                self.assertEqual(words[2:], ["start", "--receipt", str(receipt), "--directory", str(receipt.parent),
                                             "<", str(contract_file)])
                # The command and the argument name the same two files.
                self.assertEqual(block.field("Contract: "), str(contract_file))
                self.assertEqual(block.field("Receipt: "), str(receipt))
                self.assertFalse(receipt.exists())
                with tempfile.TemporaryDirectory(prefix="shiploop-cwd-") as elsewhere:
                    started = block.run(Path(elsewhere))
                self.assertEqual(Path(started["state_file"]).parent, receipt.parent)
                self.assertEqual(started["status"], "active", started)
                self.assertEqual(started["receipt"], str(receipt))
                self.assertEqual(_runtime_module()._stdout_packet(json.loads(receipt.read_text())), started)
                self.assertEqual(started["work"], json.loads(contract_file.read_text())["work"])
                self.assertEqual([started["done_argv"][2], started["next_argv"][2]], ["done", "next"])
                terminal = self.report(receipt, BLOCKED)
                self.assertEqual(terminal["status"], "stopped")
                self.assertFalse(Path(started["state_file"]).exists())

    def test_the_result_line_names_the_receipt_the_next_command_and_the_runtimes_five_report_fields(self):
        """What the finished loop leaves, what to do with it, and the report the runtime requires (SP-4)."""
        state = self.state_for("document")
        self.write(state)
        block = self.block(state)
        self.assertEqual(block.result, loops.RESULT_LINE)
        # Outcome done closes in two commands so complete stays standalone: (1) check && done_argv, then (2) complete;
        # send-back and blocked keep the stopped loop's route with standalone callback.
        for needed in ("evidence_refs", "close in two commands", "never write or edit that file yourself",
                       "with `&&` before the loop's done_argv",
                       "the callback with `check` in place of `complete`",
                       "its stdin the done report `check` wrote", "write no done report of your own",
                       "A refused check stops it before the report",
                       "run the callback above standalone", "never chained after `check` or `done_argv`",
                       "For send-back or blocked, report the loop blocked",
                       "then run the callback standalone", "run the start command above again",
                       "an active receipt: its next_argv instead", "then run the callback again"):
            self.assertIn(needed, block.result)
        self.assertNotIn("close with one shell command", block.result)
        # The Receipt it points at is the argument's, with the path the command writes.
        self.assertEqual(block.field("Receipt: "), str(loops.receipt_path(self.root, "A-document")))
        # The closing rule is the exit-evidence sentence and nothing else; the receipt and contract rule is said once,
        # where the argument is introduced.
        self.assertEqual(block.lines[-1], " ".join(loops.LOOP_RULE.split()))
        self.assertEqual(block.lines[-1], "Call an exit condition satisfied only when a command or file shows it after "
                                          "your last edit.")
        self.assertIn("do not edit that file or the receipt", loops.FOLLOW_LINE)
        self.assertIn("Never write or edit the receipt", loops.RECEIPT_RULE)

    def test_the_printed_report_fields_are_the_runtimes_required_fields_and_enums(self):
        """The text names the fields and values of the schema the real runtime hands out, not a copy that can drift."""
        state, receipt = self.start("document")
        schema = json.loads(receipt.read_text())["report_schema"]
        self.assertEqual(len(schema["required"]), 5)
        text = loops.REPORT_FIELDS
        for field in schema["required"]:
            self.assertIn(field, text)
        for field, spec in schema["properties"].items():
            if "enum" in spec:
                self.assertIn(field + " " + "|".join(spec["enum"]), text)
        self.assertEqual(text.count("nonblank text"), 1)
        for line in (loops.RESULT_LINE, loops.RESUME_RESULT_LINE):
            self.assertTrue(line.endswith(text))

    def test_a_started_loop_leads_with_resume_not_run_and_prints_no_start_command(self):
        """The runtime does not refuse a second start for one receipt, so a packet read after the start prints no
        start command (plan 6.3, LP-3): the resume line takes the RUN line's place and the result line names next_argv."""
        state = self.state_for("test")
        self.write(state)
        fresh = loops.invoke_lines(self.root, state)
        command = self.block(state).command
        self.assertEqual(fresh[:4], ["", loops.BLOCK_HEADING, loops.INVOKE_LINE, command])
        self.assertEqual(self.block(state).run(self.root)["status"], "active")
        started = loops.invoke_lines(self.root, state)
        self.assertEqual(started[:4], ["", loops.BLOCK_HEADING, loops.RESUME_LINE, loops.ARGUMENT_LEAD])
        self.assertNotIn(loops.INVOKE_LINE, started)
        self.assertNotIn(loops.FOLLOW_LINE, started)
        self.assertFalse([line for line in started if " start --receipt " in line], "no start command to run twice")
        self.assertIsNone(self.block(state).command)
        self.assertIn("do not start it again", loops.RESUME_LINE)
        self.assertIn("a second start resets it", loops.RESUME_LINE)
        # The argument and the closing rule stay for a reader who lost context; the result line has no start command.
        self.assertEqual(started[4:-2], fresh[5:-2])
        self.assertEqual(started[-2:], [loops.RESUME_RESULT_LINE, fresh[-1]])
        self.assertNotIn("start command", loops.RESUME_RESULT_LINE)
        self.assertIn("next_argv", loops.RESUME_RESULT_LINE)

    def test_the_ask_agent_implement_block_has_the_same_shape_and_one_command(self):
        """The ask-agent route's implement action prints the same block as the inline route's: command first, no argument
        after (decision 20: implement is outside ARGUMENT_STAGES, so the Contract file carries the per-step work that
        the loop's own packets state, not a line in this packet)."""
        state = dict(self.state_for("implement"), delegation="ask-agent")
        state["inner_loops"]["W1"]["action"]["id"] = "A-implement"
        self.write(state)
        lines = loops.invoke_lines(self.root, state)
        receipt, contract_file = loops.receipt_path(self.root, "A-implement"), self.root / loops.contract_path("A-implement")
        self.assertEqual(lines[:5], ["", loops.BLOCK_HEADING, loops.INVOKE_LINE,
                                     loops.start_command(loops.runtime(state), receipt, contract_file),
                                     loops.NO_ARGUMENT_FOLLOW])
        self.assertEqual(lines[5], "Contract: " + str(contract_file) + " · Receipt: " + str(receipt))
        contract = json.loads(contract_file.read_text())
        self.assertIn("Implement all of step S1 of this item's plan", contract["work"])
        self.assertNotIn(loops.ARGUMENT_BEGIN, lines)

    def test_a_missing_contract_says_blocked(self):
        state, _receipt = self.start("test")
        (self.root / loops.contract_path("A-test")).unlink()
        self.assertEqual(loops.invoke_lines(self.root, state)[-1],
                         "The loop contract is missing; report outcome blocked naming this path.")

    def test_no_runtime_prints_unavailable_with_the_blocked_route(self):
        state = dict(self.state_for("document"), improve_skill=str(self.repo / "missing" / "SKILL.md"))
        lines = loops.invoke_lines(self.root, state)
        self.assertNotIn(loops.INVOKE_LINE, lines)
        self.assertTrue(lines[-1].startswith("Unavailable: the Until Loop runtime cannot be resolved"))
        self.assertTrue(lines[-1].endswith("Report outcome blocked with this reason."))

    def test_outside_an_inner_stage_nothing_is_printed(self):
        self.assertEqual(loops.invoke_lines(self.root, {"stage": "spec"}), [])


class RenderedPacketsTests(unittest.TestCase):
    """One start route in every looped stage's printed text (plan U9): the packet file's text and the head a long packet
    prints, inline and ask-agent, name the literal command and no tool.  The offline step slice drives the navigator
    through a neutral case with synthetic results, so every inner stage's packet is the one a run prints.  (Its
    implement packet, on either route, says the loop is unavailable: the synthetic step plan has no steps; the Synthetic
    tests above cover both routes' implement block.)"""

    @classmethod
    def setUpClass(cls) -> None:
        sys.path.insert(0, str(ROOT / "test/shiploop_e2e"))
        import packets as offline
        case = json.loads((ROOT / "test/shiploop_e2e/step_cases.json").read_text())["node-fix-bug"]
        cls.renders = {(route, printed): offline.offline_packets(case, route, printed)
                       for route in ("inline", "ask-agent") for printed in (False, True)}

    def looped(self, *, only_files: bool = False):
        """(label, stage, text) of every looped stage's packet; an Improve stage's packet has its own Skill-tool line."""
        for (route, printed), packets in self.renders.items():
            if only_files and printed:
                continue
            for key, text in packets.items():
                if not key.endswith("-improve"):
                    yield f"{route} {'head' if printed else 'file'} {key}", key.split("-", 1)[1], text

    def test_every_looped_stage_prints_the_run_line_then_the_command_and_names_no_tool(self):
        seen, unavailable = set(), []
        for label, stage, text in self.looped(only_files=True):
            with self.subTest(packet=label):
                for forbidden in ("Skill tool", "skill until-loop"):
                    self.assertNotIn(forbidden, text)
                self.assertIsNone(re.search(SLASH_FORM, text), "the slash form of the loop")
                block = support.LoopBlock(text)
                if block.lines[1].startswith("Unavailable: "):
                    unavailable.append(stage)
                    continue
                seen.add(stage)
                self.assertEqual(block.lines[1], loops.INVOKE_LINE)
                self.assertTrue(block.command and block.command == block.lines[2], "the command follows the RUN line")
                if stage in loops.ARGUMENT_STAGES:
                    self.assertEqual(block.lines[3], loops.FOLLOW_LINE)
                    self.assertEqual(block.begins, [4], "the argument follows the command")
                else:
                    # Decision 20: outside ARGUMENT_STAGES no argument is printed; only the Contract/Receipt line.
                    self.assertEqual(block.lines[3], loops.NO_ARGUMENT_FOLLOW)
                    self.assertTrue(block.lines[4].startswith("Contract: ") and " · Receipt: " in block.lines[4])
                    self.assertFalse(block.begins, "no argument markers outside ARGUMENT_STAGES")
                self.assertEqual(len([line for line in block.lines if " start --receipt " in line]), 1)
        for label, _stage, text in self.looped():
            if "head " in label and len(text.encode("utf-8")) <= nav.ENVELOPE_LIMIT and "Full packet: " in text:
                with self.subTest(envelope=label):
                    self.assertIn("Until Loop required", text)
        self.assertEqual(seen, set(stage_spec.INNER) - {"implement"}, "every other inner stage was rendered with its block")
        self.assertEqual(set(unavailable), {"implement"})

    def test_the_head_and_the_test_stage_name_the_argument_by_its_name_not_the_slash_form(self):
        texts = [text for _label, _stage, text in self.looped(only_files=True)]
        self.assertTrue(any(nav.DONE_WHEN_LOOP in text for text in texts))
        self.assertIn("the Until Loop argument below", nav.DONE_WHEN_LOOP)
        floors = [text for _label, stage, text in self.looped(only_files=True) if stage == "test"]
        self.assertTrue(floors and all("recorded command in the Until Loop argument above from " in text for text in floors))


class CheckTerminalTests(Synthetic):
    def test_a_complete_satisfied_receipt_supports_done_only(self):
        for stage, classification in (("implement", "non-trivial"), ("document", "trivial")):
            with self.subTest(stage=stage):
                state, receipt = self.start(stage)
                refs = {"evidence_refs": [str(receipt)]}
                self.refused(state, {"outcome": "done", **refs}, f"the {stage} loop is still active")
                final = self.report(receipt, dict(TRIVIAL, classification=classification))
                self.assertEqual(final["status"], "complete", final)
                loops.check_terminal(self.root, state, {"outcome": "done", **refs})
                # repeat is retired: the bound Until Loop repeats the work, so no outcome repeats the graph.
                self.refused(state, {"outcome": "repeat", **refs},
                             f"{stage} accepts only done, blocked, send-back; the bound Until Loop repeats the work.*"
                             r"\(got outcome 'repeat'\)")
                self.refused(state, {**refs},
                             f"{stage} accepts only done, blocked, send-back; .*"
                             r"\(got outcome None\)")
                self.refused(state, {"outcome": "send-back", **refs}, f"a complete {stage} loop reports outcome done")
                # ShipLoop lists the receipt itself (U10, X-15): the check needs only the file, and returns it.
                self.assertEqual(loops.check_terminal(self.root, state, {"outcome": "done", "evidence_refs": []}), receipt)
                self.assertEqual(loops.cite_receipt({"outcome": "done", "evidence_refs": []}, receipt)["evidence_refs"],
                                 [str(receipt)])
                self.refused(self.state_for(stage, title="Other title"), {"outcome": "done", **refs},
                             "not from a run of this action's contract")

    def test_an_active_receipt_is_reported_before_the_contract_is_compared(self):
        """E4 (run-insights plan 8.5): a live run from another contract must end first, because the runtime refuses a new
        start over an active receipt, so a contract mismatch named first would send the model to a start command that is
        refused.  Once the run ends, the same result is refused for its contract."""
        state, receipt = self.start("document")
        other = self.state_for("document", title="Other title")
        refs = {"evidence_refs": [str(receipt)]}
        self.refused(other, {"outcome": "done", **refs}, "the document loop is still active")
        self.refused(other, {"outcome": "send-back", **refs}, "the document loop is still active")
        self.report(receipt, TRIVIAL)
        self.refused(other, {"outcome": "done", **refs}, "not from a run of this action's contract")
        loops.check_terminal(self.root, state, {"outcome": "done", **refs})

    def test_cite_receipt_lists_the_checked_receipt_once_and_changes_nothing_else(self):
        receipt = Path("/run/loops/A-terminal.json")
        base = {"outcome": "done", "summary": "s", "evidence_refs": ["/run/notes/a.md"]}
        cited = loops.cite_receipt(base, receipt)
        self.assertEqual(cited, {**base, "evidence_refs": ["/run/notes/a.md", str(receipt)]})
        self.assertEqual(base["evidence_refs"], ["/run/notes/a.md"])             # the submitted mapping is not changed
        self.assertIs(loops.cite_receipt(cited, receipt), cited)                  # already listed: as it is
        self.assertEqual(loops.cite_receipt({"outcome": "done"}, receipt)["evidence_refs"], [str(receipt)])
        self.assertIs(loops.cite_receipt(base, None), base)                       # no receipt was checked
        text = {"outcome": "done", "evidence_refs": "not a list"}
        self.assertIs(loops.cite_receipt(text, receipt), text)                    # a malformed field is left to its gate

    def test_a_blocked_result_before_the_loop_started_checks_no_receipt_and_cites_none(self):
        state = self.state_for("reflect-and-revise")
        self.write(state)
        result = {"outcome": "blocked", "evidence_refs": []}
        self.assertIsNone(loops.check_terminal(self.root, state, result))
        self.assertIs(loops.cite_receipt(result, None), result)

    def test_a_missing_receipt_refuses_done_with_the_start_command_and_accepts_blocked(self):
        state = self.state_for("reflect-and-revise")
        self.write(state)
        receipt = loops.receipt_path(self.root, "A-reflect-and-revise")
        start = loops.start_command(loops.runtime(state), receipt, self.root / loops.contract_path("A-reflect-and-revise"))
        with self.assertRaises(loops.LoopError) as caught:
            loops.check_terminal(self.root, state, {"outcome": "done", "evidence_refs": [str(receipt)]})
        self.assertIn("the reflect-and-revise loop has not run: no receipt exists at " + str(receipt),
                      str(caught.exception))
        self.assertIn("Start it with: " + start, str(caught.exception))
        loops.check_terminal(self.root, state, {"outcome": "blocked", "evidence_refs": []})
        self.refused(state, {"outcome": "send-back", "evidence_refs": []}, "reflect-and-revise accepts only done, blocked;")

    def test_a_blocked_stop_supports_blocked_or_send_back_and_a_cancelled_one_nothing(self):
        state, receipt = self.start("test-spec")
        self.assertEqual(self.report(receipt, BLOCKED)["status"], "stopped")
        for outcome in ("blocked", "send-back"):
            loops.check_terminal(self.root, state, {"outcome": outcome, "evidence_refs": [str(receipt)]})
        self.refused(state, {"outcome": "done", "evidence_refs": [str(receipt)]},
                     "a test-spec loop stopped as blocked reports outcome blocked, with awaiting, or send-back")
        state, receipt = self.start("step-plan")
        self.report(receipt, CANCELLED)
        for outcome in ("done", "blocked"):
            self.refused(state, {"outcome": outcome, "evidence_refs": [str(receipt)]},
                         "the step-plan loop was cancelled after 1 iterations; it has no iteration limit")
        # A packet read after the start prints no start command (a second start resets the loop), so the refusal that
        # tells the model to start again carries it.
        command = loops.start_command(loops.runtime(state), receipt, self.root / loops.contract_path("A-step-plan"))
        with self.assertRaises(loops.LoopError) as caught:
            loops.check_terminal(self.root, state, {"outcome": "done", "evidence_refs": [str(receipt)]})
        self.assertIn("start the loop again with " + command + " and run it", str(caught.exception))

    def test_a_receipt_the_runtime_did_not_write_is_refused(self):
        state, receipt = self.start("document")
        self.report(receipt, TRIVIAL)
        result = {"outcome": "done", "evidence_refs": [str(receipt)]}
        genuine = json.loads(receipt.read_text())
        receipt.write_text(json.dumps({k: v for k, v in genuine.items() if k != "status_semantics"}))
        self.refused(state, result, "not a complete Until Loop receipt")
        receipt.write_text(json.dumps(dict(genuine, receipt=str(receipt) + ".other")))
        self.refused(state, result, "not written by a run started with --receipt")
        receipt.write_text(json.dumps(dict(genuine, done_argv=["x"])))
        self.refused(state, result, "still offers a next or done command")
        receipt.write_text("not json")
        self.refused(state, result, "is not valid JSON")

    def test_an_opened_send_back_is_accepted_at_implement_and_document_and_opens_nothing_else(self):
        """The marker of a refused done (``open_send_back``) lets that action's send-back past its completed loop, at both
        stages whose gate writes it, and no other outcome."""
        for stage in ("implement", "document"):
            with self.subTest(stage=stage):
                state, receipt = self.start(stage)
                refs = {"evidence_refs": [str(receipt)]}
                self.report(receipt, TRIVIAL)
                self.refused(state, {"outcome": "send-back", **refs}, f"a complete {stage} loop reports outcome done")
                loops.open_send_back(self.root, "A-" + stage, "Restore spec.md to what HEAD holds.\nFound: ...")
                self.assertIsNone(loops.check_terminal(self.root, state, {"outcome": "send-back", **refs}))
                self.refused(state, {"outcome": "blocked", **refs}, f"a complete {stage} loop reports outcome done")
                self.assertEqual(loops.check_terminal(self.root, state, {"outcome": "done", **refs}), receipt)

    def test_outside_an_inner_stage_there_is_no_loop_to_check(self):
        self.refused({"stage": "spec"}, {"outcome": "done"}, "not in an inner stage")


# A done document result: its knowledge record is required (design T §9.1 2b-3).
DOC_DONE = dict(fx.DONE, knowledge=dict(fx.KNOWLEDGE_NONE))


class NavigatorLoopTests(fx.RunDriver):
    """The navigator's ``complete`` checks the receipt first, at every inner stage (here document, the step's last).

    Document's done needs its knowledge record, so the accepted results here carry it (``DOC_DONE``)."""

    def receipt(self) -> Path:
        return loops.receipt_path(self.run_dir, self.action())

    def test_emitted_launch_resumes_and_check_done_complete_accepts_once(self):
        self.start()
        self.drive_to("document")  # Synthetic predecessor setup; this action uses only the emitted launch below.
        packet_text = self.packet()
        action = self.action()
        receipt = self.receipt()
        active = support.LoopBlock(packet_text).run(self.base)
        backing = Path(active["state_file"])
        self.assertEqual(backing.parent, receipt.parent)
        before_state = (self.run_dir / "state.md").read_bytes()
        before_backing = backing.read_bytes()
        resumed = subprocess.run(active["next_argv"], cwd=self.base, text=True, capture_output=True,
                                 check=True, timeout=30)
        self.assertEqual(json.loads(resumed.stdout), active)
        self.assertEqual(backing.read_bytes(), before_backing)
        command = callback_argv(packet_text)
        result = dict(DOC_DONE, headline="Fixture documentation checked.", assumptions=[], evidence_refs=[str(receipt)])
        store.write_record(callback_result_path(packet_text), result)
        check = ["check" if word == "complete" else word for word in command]
        checked = subprocess.run(check, cwd=self.base, text=True, capture_output=True, timeout=60)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertIn("the check says yes for document", checked.stdout)
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before_state)
        terminal = subprocess.run(active["done_argv"], input=json.dumps(TRIVIAL), cwd=self.base, text=True,
                                  capture_output=True, check=True, timeout=30)
        final = json.loads(terminal.stdout)
        self.assertEqual((final["status"], final["progress"]["action_number"]), ("complete", 1))
        self.assertFalse(backing.exists())
        terminal_bytes = receipt.read_bytes()
        self.assertEqual(json.loads(terminal_bytes), final)
        revision = self.state()["revision"]
        accepted = subprocess.run(command, cwd=self.base, text=True, capture_output=True, timeout=60)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        state = self.state()
        self.assertEqual(state["revision"], revision + 1)
        self.assertEqual(state["active_improve"]["action_id"], action)
        self.assertEqual(state["active_improve"]["stage"], "document")
        self.assertEqual(state["active_improve"]["seed_result"]["outcome"], "done")
        self.assertIn(str(receipt), state["active_improve"]["seed_result"]["evidence_refs"])
        self.assertEqual(receipt.read_bytes(), terminal_bytes)

    def test_active_restart_and_lost_state_refuse_without_replacing_receipt(self):
        self.start()
        self.drive_to("document")  # Synthetic predecessor setup, not evidence for this launch.
        block = support.LoopBlock(self.packet())
        active = block.run(self.base)
        receipt = self.receipt()
        backing = Path(active["state_file"])
        before_receipt = receipt.read_bytes()
        before_state = (self.run_dir / "state.md").read_bytes()
        for lost in (False, True):
            with self.subTest(lost=lost):
                if lost:
                    backing.unlink()  # Intentional loss of this fixture's allocated state only.
                    missing = subprocess.run(active["next_argv"], text=True, capture_output=True, timeout=30)
                    self.assertNotEqual(missing.returncode, 0)
                    self.assertEqual(json.loads(missing.stdout)["status"], "error")
                    self.assertFalse(backing.exists())
                    self.assertEqual(receipt.read_bytes(), before_receipt)
                files = set(receipt.parent.iterdir())
                restart = subprocess.run(block.command, shell=True, cwd=self.base, text=True,
                                         capture_output=True, timeout=30)
                self.assertNotEqual(restart.returncode, 0)
                self.assertIn("receipt already exists and is not a finished Until Loop receipt",
                              restart.stdout + restart.stderr)
                self.assertEqual(set(receipt.parent.iterdir()), files)
                self.assertEqual(receipt.read_bytes(), before_receipt)
                with self.assertRaisesRegex(nav.NavigatorError, "loop is still active"):
                    self.submit(dict(DOC_DONE, evidence_refs=[str(receipt)]))
                self.assertEqual((self.run_dir / "state.md").read_bytes(), before_state)

    def run_loop(self, reports: list, *, contract_edit=None) -> dict:
        """Start the packet's printed command, submit ``reports`` in order; the runtime writes the receipt."""
        # The command is the one the packet prints (owner, 2026-10-16), split into words so a test can edit the contract.
        # A packet read after the start prints none (a second start resets the loop): a test that starts again on
        # purpose builds the same command the gate names.
        block = support.LoopBlock(self.packet())
        command = loops.start_command(loops.runtime(self.state()), self.receipt(), Path(block.field("Contract: ")))
        self.assertIn(block.command, (command, None))
        words = shlex.split(command)
        self.assertEqual(words[-2], "<")
        contract = json.loads(Path(words[-1]).read_text())
        if contract_edit is not None:
            contract_edit(contract)
        packet = json.loads(subprocess.run(words[:-2], input=json.dumps(contract), text=True,
                                           capture_output=True, check=True, timeout=30).stdout)
        for report in reports:
            self.assertEqual(packet["status"], "active")
            packet = json.loads(subprocess.run(packet["done_argv"], input=json.dumps(report), text=True,
                                               capture_output=True, check=True, timeout=30).stdout)
        self.assertEqual(_runtime_module()._stdout_packet(json.loads(self.receipt().read_text())), packet)
        return json.loads(self.receipt().read_text())

    def submit(self, result: dict) -> str:
        return self.complete(result, prepare_inner=False)

    def hook_status(self) -> dict:
        result = subprocess.run([sys.executable, str(ROOT / "skills/shiploop/scripts/shiploop"), "hook-status",
                                 "--run-dir", str(self.run_dir)], capture_output=True, text=True, check=False, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_completion_recovery(self, paths: list[Path]) -> None:
        import shiploop_keepalive as keepalive
        from unittest import mock
        snapshot = lambda: [path.read_bytes() if path.exists() else None for path in paths]
        before, status = snapshot(), self.hook_status()
        binding = {"run_dir": str(self.run_dir), "run_id": status["run_id"]}
        with mock.patch.object(keepalive, "claim_owner", return_value=True):
            decisions = [keepalive._decide("codex", "owner", binding) for _ in range(2)]
        self.assertEqual(snapshot(), before)
        self.assertEqual(self.hook_status()["action"], status["action"])
        self.assertEqual(self.hook_status()["progress"], status["progress"])
        self.assertEqual(status["status"], "active")
        self.assertEqual([row["decision"] for row in decisions], ["continue", "allow"])
        self.assertEqual(decisions[1]["why"], "no progress")
        reason = keepalive._continue_reason(status)
        self.assertIn(f"run `{status['next']}` and follow the packet", reason)
        for forbidden in (" start ", "restart", " done ", " complete ", "already recorded"):
            self.assertNotIn(forbidden, reason)
        self.assertEqual(status["completion"], "")
        self.assertEqual(decisions[0]["reason"], reason)

    def test_a_stage_loop_moves_the_stop_hooks_progress_and_next_reprints_its_commands(self):
        # End to end on a real run: hook-status reads the stage's real receipt, so a model working a stage's Until Loop
        # is never released as idle. The stop now names the loop report; context-loss recovery still reprints the packet.
        import shiploop_keepalive as keepalive
        self.start()
        self.drive_to("step-plan")
        before = self.hook_status()
        self.run_loop([])
        active = self.hook_status()
        self.assertNotEqual(active["progress"], before["progress"])
        self.assertIn(active["completion"], keepalive._continue_reason(active))
        reprint = subprocess.run(shlex.split(active["next"]), text=True, capture_output=True, check=True,
                                 timeout=60).stdout
        self.assertIn(f"--action={active['action']}", reprint)  # the step's own callback

    def test_missing_done_repeated_stops_keep_the_same_partial_action(self):
        import shiploop_keepalive as keepalive
        from unittest import mock
        self.start()
        self.drive_to("implement")
        packet = self.run_loop([MATERIAL])  # one recorded iteration must survive
        partial = self.repo / "a.py"
        partial.write_text("x = 17  # partial implementation\n")
        paths = [self.run_dir / "state.md", self.receipt(), Path(packet["state_file"]), partial]
        hashes = lambda: [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]
        before, status = hashes(), self.hook_status()
        binding = {"run_dir": str(self.run_dir), "run_id": status["run_id"]}
        with mock.patch.object(keepalive, "claim_owner", return_value=True):
            decisions = [keepalive._decide("codex", "owner", binding) for _ in range(3)]
        self.assertEqual([row["decision"] for row in decisions], ["continue"] * 3)
        instructions = status["completion"]
        self.assertIn(shlex.join(packet["done_argv"]), instructions)
        self.assertIn("unsatisfied", instructions)
        self.assertNotIn(" start ", instructions)
        self.assertNotIn(" complete ", instructions)
        self.assertIn(instructions, keepalive._driver_prompt(status))
        for row in decisions:
            self.assertIn(instructions, row["reason"])
            self.assertNotIn(f"run `{status['next']}` and follow", row["reason"])
        self.assertEqual(hashes(), before)
        self.assertEqual(self.hook_status()["action"], status["action"])
        self.assertEqual(self.hook_status()["progress"], status["progress"])

    def test_rejected_done_stays_pending_then_names_only_the_stage_callback(self):
        import shiploop_keepalive as keepalive
        from unittest import mock
        self.start()
        self.drive_to("document")
        packet = self.run_loop([])
        status = self.hook_status()
        binding = {"run_dir": str(self.run_dir), "run_id": status["run_id"]}
        with mock.patch.object(keepalive, "claim_owner", return_value=True):
            keepalive._decide("codex", "owner", binding)
            refused = subprocess.run(packet["done_argv"], input="{}", text=True, capture_output=True)
            self.assertNotEqual(refused.returncode, 0)
            self.assertEqual(keepalive._decide("codex", "owner", binding)["decision"], "continue")
            # run_loop returns the full receipt (its stdout form is checked inside run_loop), so the refused done
            # must leave that receipt the same JSON; a stdout form spills cold fields above 8,500 B.
            self.assertEqual(json.loads(self.receipt().read_text()), packet)
            for _ in range(2):
                with self.assertRaises(nav.NavigatorError):
                    self.submit(DOC_DONE)  # callback cannot skip the active loop
                self.assertEqual(keepalive._decide("codex", "owner", binding)["decision"], "continue")
            terminal = json.loads(subprocess.run(packet["done_argv"], input=json.dumps(TRIVIAL), text=True,
                                                 capture_output=True, check=True).stdout)
            pending = self.hook_status()
            callback = nav._first_callback_lines(fx.CORE, self.run_dir, self.state())[0]
            self.assertIn(callback, pending["completion"])
            self.assertNotIn(" done ", pending["completion"])
            self.assertEqual(terminal["status"], "complete")
            for _ in range(2):
                self.assertEqual(keepalive._decide("codex", "owner", binding)["decision"], "continue")
        self.assertEqual(pending["action"], status["action"])
        self.submit(DOC_DONE)
        self.assertEqual(self.state()["active_improve"]["action_id"], status["action"])
        self.assertNotEqual(self.state()["active_improve"]["improve_action"], status["action"])
        self.assertEqual(self.state()["revision"], pending["revision"] + 1)
        self.finish_improve()  # the existing fixture settles the separate Improve obligation
        self.assertEqual(sum(row["action"] == status["action"] for row in self.state()["history"]), 1)

    def test_inline_improve_continuation_respects_receipt_and_recorded_pass(self):
        self.start()
        self.drive_to("spec", improve_stage="spec")
        child = self.state()["active_improve"]
        import shiploop_standalone_improve as standalone
        receipt = standalone.receipt_path(child)
        packet = json.loads(receipt.read_text())
        self.assertEqual(packet["status"], "active")
        active = self.hook_status()["completion"]
        self.assertIn("improve-pass", active)
        self.assertNotIn(shlex.join(packet["done_argv"]), active)
        self.assertNotIn(" complete ", active)
        reviews = receipt.parent / "reviews"
        reviews.mkdir(exist_ok=True)
        number = packet["progress"]["action_number"]
        # Synthetic recorded pass: only reminder routing, not a claimed Improve acceptance.
        record = reviews / f"pass-{number}.json"
        report = reviews / f"report-{number}.json"
        record.write_text(json.dumps({"pass": number}))
        report.write_text(json.dumps(TRIVIAL))
        for fields in ({"exit_assessment": "invalid"}, {"exit_assessment": []}, {"evidence": ""}, {"handoff": 3},
                       {"classification": "unresolved"}):
            with self.subTest(invalid_report=fields):
                report.write_text(json.dumps(dict(TRIVIAL, **fields)))
                self.assert_completion_recovery([self.run_dir / "state.md", receipt, record, report,
                                                 Path(packet["state_file"])])
        for assessment in ("unsatisfied", "unknown"):
            report.write_text(json.dumps(dict(TRIVIAL, classification="unresolved", exit_assessment=assessment)))
            recorded = self.hook_status()["completion"]
            self.assertIn(shlex.join(packet["done_argv"]), recorded)
            self.assertIn("Do not record the pass again", recorded)
        report.write_text(json.dumps(TRIVIAL))
        before = [path.read_bytes() for path in (receipt, record, report)]
        recorded = self.hook_status()["completion"]
        self.assertIn(shlex.join(packet["done_argv"]) + " < " + shlex.quote(str(report)), recorded)
        self.assertNotIn("improve-pass", recorded)
        self.assertEqual([path.read_bytes() for path in (receipt, record, report)], before)
        terminal = subprocess.run(packet["done_argv"], input=report.read_text(), text=True,
                                  capture_output=True, check=True)
        self.assertEqual(json.loads(terminal.stdout)["status"], "complete")
        full_receipt_text = receipt.read_text()
        completed = json.loads(full_receipt_text)
        self.assertEqual(completed["status"], "complete")
        for fields in ({"last_report": dict(TRIVIAL, continuation_assessment="cancelled")},
                       {"last_report": dict(TRIVIAL, evidence=[])},
                       {"progress": dict(completed["progress"], trivial_streak=0)}):
            with self.subTest(invalid_terminal=fields):
                receipt.write_text(json.dumps(dict(completed, **fields)))
                self.assert_completion_recovery([self.run_dir / "state.md", receipt, record, report,
                                                 Path(packet["state_file"])])
        receipt.write_text(full_receipt_text)
        self.assertIn(nav._first_callback_lines(fx.CORE, self.run_dir, self.state())[0],
                      self.hook_status()["completion"])

    def test_stopped_or_unreadable_improve_uses_generic_recovery_and_can_stop_without_progress(self):
        self.start()
        self.drive_to("spec", improve_stage="spec")
        import shiploop_standalone_improve as standalone
        receipt = standalone.receipt_path(self.state()["active_improve"])
        packet = json.loads(receipt.read_text())
        stopped = subprocess.run(packet["done_argv"], input=json.dumps(BLOCKED), text=True,
                                 capture_output=True, check=True)
        self.assertEqual(json.loads(stopped.stdout)["status"], "stopped")
        partial = self.repo / "partial-review.md"
        partial.write_text("Partial review must survive recovery.\n")
        for label, value in (("stopped", receipt.read_bytes()), ("malformed", b"{broken"), ("missing", None)):
            with self.subTest(receipt=label):
                if value is None:
                    receipt.unlink()
                else:
                    receipt.write_bytes(value)
                self.assert_completion_recovery([self.run_dir / "state.md", receipt, partial])

    def test_foreign_or_oversized_receipt_uses_generic_recovery_and_can_stop_without_progress(self):
        self.start()
        self.drive_to("implement")
        packet = self.run_loop([])
        for field, value in (("work", "foreign work"), ("receipt", "/foreign/packet.json"), ("status", "unsupported")):
            with self.subTest(field=field):
                self.receipt().write_text(json.dumps(dict(packet, **{field: value})))
                self.assert_completion_recovery([self.run_dir / "state.md", self.receipt(),
                                                 Path(packet["state_file"])])
        self.receipt().write_bytes(b" " * (4 * 1024 * 1024 + 1))
        self.assert_completion_recovery([self.run_dir / "state.md", self.receipt(), Path(packet["state_file"])])

    def test_unbound_or_delegated_improve_has_no_completion_operation(self):
        self.start()
        self.drive_to("spec", improve_stage="spec")
        state = self.state()
        before = (self.run_dir / "state.md").read_bytes()
        for route, skill in (("inline", None), ("ask-agent", state["active_improve"]["skill"])):
            with self.subTest(route=route):
                changed = dict(state, delegation=route, active_improve=dict(state["active_improve"], skill=skill))
                self.assertEqual(nav.completion_instructions(fx.CORE, self.run_dir, changed), "")
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)

    def test_unreadable_receipt_keeps_the_driver_no_progress_exit(self):
        import shiploop_keepalive as keepalive
        self.start()
        self.drive_to("spec", improve_stage="spec")
        import shiploop_standalone_improve as standalone
        receipt = standalone.receipt_path(self.state()["active_improve"])
        receipt.write_text("{broken")
        before = [(self.run_dir / "state.md").read_bytes(), receipt.read_bytes()]
        calls, lines = [], []
        def runner(argv, **kwargs):
            calls.append(argv)
            self.assertLessEqual(len(calls), 2, "unreadable receipt must not exempt driver stalls")
            return subprocess.CompletedProcess(argv, 0, "", "")
        code = keepalive.drive("claude", str(self.run_dir), session_timeout=60, extra=[], cwd=None,
                               out=lines.append, runner=runner)
        self.assertEqual((code, len(calls)), (keepalive.EXIT_STUCK, 2))
        self.assertIn("two sessions in a row", lines[-1])
        for argv in calls:
            self.assertIn(f"run `{self.hook_status()['next']}` and follow the packet", argv[2])
        self.assertEqual([(self.run_dir / "state.md").read_bytes(), receipt.read_bytes()], before)
        self.assertEqual(self.hook_status()["status"], "active")

    def test_the_implement_packet_and_its_loop_carry_the_stuck_rule(self):
        # What the model receives at implement (owner, 2026-10-28: a criterion, not a count): the duty in the packet,
        # and the Repeat condition in the Until Loop's own instruction at every iteration.
        self.start()
        self.drive_to("implement")
        packet = " ".join(self.packet().split())
        repeat_text = " ".join(self.run_loop([])["conditions"]["repeat"].split())
        for name, text in (("packet", packet), ("loop repeat condition", repeat_text)):
            with self.subTest(text=name):
                self.assertIn(stage_spec.STUCK_FIX, text)
                self.assertNotIn("genuine fix attempts", text)

    def test_the_packet_carries_the_invoke_block_and_the_entry_wrote_the_contract(self):
        self.start()
        self.drive_to("document")
        packet = self.packet()
        self.assertIn(loops.INVOKE_LINE, packet)
        contract = json.loads((self.run_dir / loops.contract_path(self.action())).read_text())
        self.assertEqual(contract, loops.contract(self.run_dir, self.state(), self.action()))
        self.assertEqual(contract["workspace"], str(self.repo))
        # Decision 20: document is outside ARGUMENT_STAGES, so the packet prints no "Work: ..." line; the Work lives
        # only in the Contract file (what the loop's own packets state each time).
        self.assertNotIn("\nWork: " + contract["work"] + "\n", packet)
        self.assertIn("Contract: " + str(self.run_dir / loops.contract_path(self.action())) + " · Receipt: "
                      + str(self.receipt()), packet)
        block = support.LoopBlock(packet)
        self.assertEqual((len(block.begins), len(block.ends)), (0, 0))
        self.assertFalse(block.printed_argument)
        self.assertEqual(block.field("Contract: "), str(self.run_dir / loops.contract_path(self.action())))
        self.assertEqual(block.field("Receipt: "), str(self.receipt()))

    def test_the_runtimes_printed_packets_state_the_contracts_work_exit_and_repeat(self):
        """E5 (decision 20, owner 2026-10-18): a loop stage's packet outside loops.ARGUMENT_STAGES prints no argument,
        only the Contract and Receipt files, because the runtime states the contract's Work, Exit and Repeat in every
        packet it prints: start, next and each active done.  This pins that stdout (not the receipt) carries them, so a
        model that started the loop reads the conditions there."""
        self.start()
        self.drive_to("implement")
        packet = self.packet()
        self.assertNotIn(loops.ARGUMENT_BEGIN, packet)
        self.assertIn(nav.DONE_WHEN_LOOP_PACKETS, packet)
        block = support.LoopBlock(packet)
        self.assertFalse(block.printed_argument)
        contract = json.loads(Path(block.field("Contract: ")).read_text())
        words = shlex.split(block.command)

        def printed(argv, stdin):
            out = subprocess.run(argv, input=stdin, text=True, capture_output=True, check=True, timeout=30).stdout
            for text in (contract["work"], contract["exit_condition"], contract["repeat_condition"]):
                self.assertIn(json.dumps(text)[1:-1], out)  # verbatim, as JSON string content
            return json.loads(out)

        started = printed(words[:-2], json.dumps(contract))
        self.assertEqual((started["work"], started["conditions"]["exit"], started["conditions"]["repeat"]),
                         (contract["work"], contract["exit_condition"], contract["repeat_condition"]))
        printed(started["next_argv"], "")
        after = printed(started["done_argv"], json.dumps(MATERIAL))
        self.assertEqual(after["status"], "active")

    def test_a_run_without_an_improve_card_uses_the_bundled_runtime(self):
        """Since 2026-10-10 every inner stage runs a loop, so a run that selected no Improve card binds the improve
        skill bundled beside ShipLoop instead of printing the loop as unavailable."""
        self.start(improve_skill="")
        self.drive_to("document")
        packet = self.packet()
        self.assertIn(loops.INVOKE_LINE, packet)
        # The packet names the bundled runtime's script in the command it prints, not a card to read.
        self.assertIn(" " + str(fx.ROOT / "skills/improve/runtime/until-loop/scripts/until_loop_ephemeral.py") + " start ",
                      packet)
        self.assertNotIn("ADAPTER.md", packet.split("Until Loop (no iteration limit")[1])
        self.assertNotIn("Unavailable:", packet)

    def test_a_completed_loop_is_accepted_as_done(self):
        self.start()
        self.drive_to("document")
        terminal = self.run_loop([MATERIAL, TRIVIAL])
        self.assertEqual((terminal["status"], terminal["progress"]["action_number"]), ("complete", 2))
        self.submit(dict(DOC_DONE, evidence_refs=[str(self.receipt())]))
        self.assertEqual(self.state()["active_improve"]["stage"], "document", "accepted: the step's review starts")

    def test_done_without_a_matching_receipt_is_refused_and_nothing_is_saved(self):
        self.start()
        self.drive_to("document")
        before = (self.run_dir / "state.md").read_bytes()
        for result, message in ((fx.DONE, "the document loop has not run: no receipt exists at"),
                                (dict(fx.DONE, outcome="repeat"), "document accepts only done, blocked, send-back")):
            with self.subTest(message=message), self.assertRaisesRegex(nav.NavigatorError, message):
                self.submit(result)
        edits = {"work": lambda contract: contract.update(work="Something easier."),
                 "authority": lambda contract: contract["context"].update(authority="Anything goes.")}
        for name, edit in edits.items():
            with self.subTest(edited=name):
                self.run_loop([TRIVIAL], contract_edit=edit)
                with self.assertRaisesRegex(nav.NavigatorError, "not from a run of this action's contract"):
                    self.submit(dict(fx.DONE, evidence_refs=[str(self.receipt())]))
        # Editing the contract file itself cannot reshape the loop: ShipLoop rebuilds it from state.
        contract_file = self.run_dir / loops.contract_path(self.action())
        self.assertIn("Do duty items", contract_file.read_text())  # the edit below must change the file (re-cut wording)
        contract_file.write_text(contract_file.read_text().replace("Do duty items", "Skim duty items"))
        self.run_loop([TRIVIAL])
        with self.assertRaisesRegex(nav.NavigatorError, "not from a run of this action's contract"):
            self.submit(dict(fx.DONE, evidence_refs=[str(self.receipt())]))
        self.receipt().write_text(json.dumps({"status": "complete", "conditions": [], "progress": 1}))
        with self.assertRaisesRegex(nav.NavigatorError, "not a complete Until Loop receipt"):
            self.submit(dict(fx.DONE, evidence_refs=[str(self.receipt())]))
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)

    def test_a_copied_or_live_receipt_is_refused(self):
        """Audit 2026-09-26: a six-key object copied from the contract passed as the terminal packet."""
        self.start()
        self.drive_to("document")
        before = (self.run_dir / "state.md").read_bytes()
        result = dict(fx.DONE, evidence_refs=[str(self.receipt())])
        contract = json.loads((self.run_dir / loops.contract_path(self.action())).read_text())
        self.receipt().parent.mkdir(exist_ok=True)
        self.receipt().write_text(json.dumps({
            "status": "complete", "workspace": contract["workspace"], "work": contract["work"],
            "conditions": {"exit": contract["exit_condition"], "repeat": contract["repeat_condition"]},
            "progress": {"action_number": 1, "trivial_streak": 1,
                         "required_trivial_reviews": contract["required_trivial_reviews"]},
            "context": contract["context"]}))
        with self.assertRaisesRegex(nav.NavigatorError, "not a complete Until Loop receipt"):
            self.submit(result)
        self.receipt().unlink()
        live = self.run_loop([])
        self.assertEqual(live["status"], "active")
        self.receipt().write_text(json.dumps(dict(live, status="complete", next_argv=None, done_argv=None,
                                                  report_schema=None, last_report=TRIVIAL)))
        with self.assertRaisesRegex(nav.NavigatorError, "still live"):
            self.submit(result)
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)

    def test_the_loop_has_no_iteration_limit(self):
        """Owner decision 2026-09-26: ShipLoop loops run until their exit condition holds."""
        self.start()
        self.drive_to("document")
        # Decision 20: document is outside ARGUMENT_STAGES, so the repeat condition (which carries this text) lives
        # only in the Contract file, not the printed packet.
        contract = json.loads((self.run_dir / loops.contract_path(self.action())).read_text())
        self.assertIn("there is no iteration limit", contract["repeat_condition"])
        terminal = self.run_loop([MATERIAL] * 6 + [TRIVIAL])
        self.assertEqual(terminal["progress"]["action_number"], 7)
        refs = [str(self.receipt())]
        for outcome in ("send-back", "blocked"):
            with self.assertRaisesRegex(nav.NavigatorError, "a complete document loop reports outcome done"):
                self.submit(dict(fx.DONE, outcome=outcome, awaiting=SERVICE_WAIT, evidence_refs=refs))
        self.submit(dict(DOC_DONE, evidence_refs=refs))
        self.assertEqual(self.state()["active_improve"]["stage"], "document", "accepted: the step's review starts")

    def test_a_cancelled_loop_is_refused_and_a_blocked_stop_reports_blocked(self):
        self.start()
        self.drive_to("document")
        self.run_loop([MATERIAL] * 4 + [CANCELLED])
        refs = [str(self.receipt())]
        for outcome in ("done", "send-back", "blocked"):
            with self.assertRaisesRegex(nav.NavigatorError, "cancelled after 5 iterations; it has no iteration "
                                                             "limit.*pause command"):
                self.submit(dict(fx.DONE, outcome=outcome, awaiting=SERVICE_WAIT, evidence_refs=refs))
        self.receipt().unlink()
        self.run_loop([BLOCKED])
        with self.assertRaisesRegex(nav.NavigatorError, "stopped as blocked reports outcome blocked"):
            self.submit(dict(fx.DONE, evidence_refs=refs))
        self.submit(dict(fx.DONE, outcome="blocked", awaiting=SERVICE_WAIT,
                         summary="Material finding at iteration 1.", evidence_refs=refs))
        self.assertEqual(self.state()["status"], "blocked")

    def test_blocked_without_a_receipt_is_accepted(self):
        """A loop that never started (for example, no usable runtime) can still report blocked."""
        self.start()
        self.drive_to("document")
        self.assertFalse(self.receipt().exists())
        self.submit(dict(fx.DONE, outcome="blocked", awaiting=SERVICE_WAIT, summary="Until Loop runtime unavailable."))
        self.assertEqual(self.state()["status"], "blocked")

    def test_an_earlier_inner_stage_is_gated_the_same_way(self):
        """implement (no trivial review asked): done needs the receipt, and a complete non-trivial run is enough."""
        self.start()
        self.drive_to("implement")
        (self.repo / "a.py").write_text("x = 2\n")
        with self.assertRaisesRegex(nav.NavigatorError, "the implement loop has not run"):
            self.submit(fx.DONE)
        self.run_loop([MATERIAL, dict(MATERIAL, exit_assessment="satisfied", continuation_assessment="allowed")])
        self.submit(dict(fx.DONE, evidence_refs=[str(self.receipt())], learned=["none"], decisions=["none"]))
        # Accepted: the step's test stage follows (design T §8); its review comes after the step's document stage.
        state = self.state()
        self.assertIsNone(state["active_improve"])
        self.assertEqual(nav.current_stage(state), "test")


class DutyTests(unittest.TestCase):
    def test_no_inner_duty_tells_the_model_to_write_the_receipt_the_packet_says_not_to_touch(self):
        """The duty once said to save every packet to a "printed latest-packet path" and the terminal one byte for
        byte; the packet prints a receipt the runtime writes and tells the model not to write or edit it."""
        for stage in loops.STAGES:
            duty = prompts.DUTIES[stage]
            with self.subTest(stage):
                self.assertNotIn("latest-packet", duty)
                self.assertNotIn("byte for byte", duty)
        self.assertIn("do not write or edit it", loops.RECEIPT_LINE)



class MissingContractTests(unittest.TestCase):
    """A run that reached an inner stage without a transition (a seeded run; a recovery after the file was lost) gets the
    stage's contract when ShipLoop prints its packet. The first live step slices on the 8 stages (2026-10-10) stopped at
    step-plan with "The loop contract is missing; report outcome blocked": the seed records the earlier stages in state,
    so no complete wrote the contract."""

    def test_next_writes_the_contract_of_a_run_seeded_at_step_plan(self) -> None:
        with tempfile.TemporaryDirectory(prefix="shiploop-missing-contract-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            run = Path(temp).resolve() / "run"
            run.mkdir()
            state = nav.new_state(str(repo), "Build a thing.", delegation="inline")
            while nav.current_stage(state) != "step-plan":
                here, action = nav.current_stage(state), nav.current_action(state)["id"]
                extra = {"work_items": [{"id": "W1", "title": "one", "context": "c"}]} if here == "plan" else {}
                state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic", **extra})
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, action, {"summary": "Synthetic review"})
            nav.save(run, state)
            action = nav.current_action(state)["id"]
            contract = run / loops.contract_path(action)
            self.assertFalse(contract.exists())
            printed = subprocess.run([sys.executable, "-B", str(ROOT / "skills/shiploop/scripts/shiploop"), "next",
                                      "--run-dir", str(run)], capture_output=True, text=True,
                                     env={**__import__("os").environ, "SHIPLOOP_PROGRESS": "off"})
            self.assertEqual(printed.returncode, 0, printed.stderr)
            self.assertTrue(contract.is_file())
            self.assertEqual(json.loads(contract.read_text()), loops.contract(run, state, action))
            self.assertNotIn("The loop contract is missing", (run / "packets" / (action + ".md")).read_text())
            packet_text = (run / "packets" / (action + ".md")).read_text()
            active = support.LoopBlock(packet_text).run(repo)
            backing = Path(active["state_file"])
            self.assertEqual(backing.parent, run / "loops")
            self.assertEqual(active["receipt"], str(loops.receipt_path(run, action)))
            resumed = subprocess.run(active["next_argv"], text=True, capture_output=True, check=True, timeout=30)
            self.assertEqual(json.loads(resumed.stdout), active)
            stopped = subprocess.run(active["done_argv"], input=json.dumps(BLOCKED), text=True,
                                     capture_output=True, check=True, timeout=30)
            self.assertEqual(json.loads(stopped.stdout)["status"], "stopped")
            self.assertFalse(backing.exists())


    def test_a_check_inside_the_loop_accepts_the_prefilled_receipt_before_it_exists(self) -> None:
        """The live hello run on 13d278dd (2026-10-11) was refused "evidence_refs cite files that do not exist: ...
        loops/<action>-terminal.json. Write the file" for a check (then --check-only) inside the loop: the receipt is the
        runtime's, so a check from inside the loop must not ask the model to write it."""
        with tempfile.TemporaryDirectory(prefix="shiploop-check-receipt-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            run = Path(temp).resolve() / "run"
            run.mkdir()
            state = nav.new_state(str(repo), "Build a thing.", delegation="inline")
            while nav.current_stage(state) != "document":
                here, action = nav.current_stage(state), nav.current_action(state)["id"]
                extra = ({"work_items": [{"id": "W1", "title": "one", "context": "c"}]} if here == "plan" else
                         {"steps": [{"id": "S1", "task": "Make it."}]} if here == "step-plan" else {})
                state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic", **extra})
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, action, {"summary": "Synthetic review"})
            nav.save(run, state)
            action = nav.current_action(state)["id"]
            receipt = loops.receipt_path(run, action)
            self.assertFalse(receipt.exists())
            result = run / "inbox" / (action + ".md")
            result.parent.mkdir(parents=True, exist_ok=True)
            result.write_text("```shiploop-state\n" + json.dumps({"outcome": "done", "summary": "Docs updated.",
                              "headline": "Docs updated.", "evidence_refs": [str(receipt)],
                              "assumptions": [], "knowledge": fx.KNOWLEDGE_NONE}) + "\n```\n")
            cli = [sys.executable, "-B", str(ROOT / "skills/shiploop/scripts/shiploop"), "complete", "--run-dir", str(run),
                   "--action", action, "--result", str(result)]
            check = [*cli[:3], "check", *cli[4:]]
            env = {**__import__("os").environ, "SHIPLOOP_PROGRESS": "off"}
            checked = subprocess.run(check, capture_output=True, text=True, env=env)
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            self.assertNotIn("Write the file", checked.stdout + checked.stderr)
            # The real complete still needs the receipt: the loop's own check refuses, naming the start command.
            real = subprocess.run(cli, capture_output=True, text=True, env=env)
            self.assertEqual(real.returncode, 2, real.stdout + real.stderr)
            self.assertIn("has not run", real.stdout + real.stderr)


class WorkTextTests(Synthetic):
    """The Work and Repeat text of each contract cites the packet's duty items and the one command that tests a draft
    result; both were false in the artifact run (U11, SP-5, TD-6, SPEC-7, VR-6)."""

    # The pin: how many numbered duty items each inner stage's duty prints (the highest number).  A duty edit that adds,
    # drops or renumbers an item fails here, and the range its Work cites (counted from the same text) moves with it.
    # Every stage's loop does its whole duty: verify, whose last three items followed its review loop, is retired.
    DUTY_ITEMS = {"plan": 19, "step-plan": 12, "test-spec": 8, "validate-existing": 4, "implement": 7, "test": 8,
                  "document": 7, "reflect-and-revise": 4}

    def numbers(self, stage: str, route: str) -> list:
        return [int(n) for n in re.findall(r"(?m)^(\d+)\. ", prompts.duty(stage, delegation=route))]

    def work(self, stage: str, route: str = "inline") -> str:
        state = dict(self.state_for(stage), delegation=route)
        return loops.contract(self.root, state, "A-" + stage)["work"]

    def cited(self, work: str) -> list:
        """The duty items a Work line cites, from "duty items 1-7 and 9 of ..." """
        found = re.search(r"duty items ([\d, and-]+) of ", work)
        self.assertTrue(found, work)
        items = []
        for part in re.split(r", | and ", found.group(1).strip()):
            first, _, last = part.partition("-")
            items += list(range(int(first), int(last or first) + 1))
        return items

    def test_the_pinned_duty_counts_are_the_counts_the_packet_prints(self):
        for stage in loops.STAGES:
            for route in prompts.DELEGATIONS:
                with self.subTest(stage=stage, route=route):
                    found = self.numbers(stage, route)
                    self.assertEqual(max(found), self.DUTY_ITEMS[stage])
                    self.assertEqual(found, sorted(found))

    def test_each_work_cites_the_duty_items_the_packet_prints_and_the_loop_does_and_no_other(self):
        for stage in loops.STAGES:
            for route in prompts.DELEGATIONS:
                with self.subTest(stage=stage, route=route):
                    printed = self.numbers(stage, route)
                    self.assertEqual(self.cited(self.work(stage, route)), printed)

    def test_the_ranges_read_as_ranges(self):
        self.assertIn("duty items 1-19 of ", self.work("plan"))
        self.assertIn("duty items 1-12 of ", self.work("step-plan"))
        self.assertIn("duty items 1-4 of ", self.work("reflect-and-revise", "ask-agent"))
        self.assertIn("duty items 1-7 of ", self.work("document", "inline"))

    def test_the_cited_range_follows_the_duty_text_it_is_generated_from(self):
        """A renumbering cannot leave a stale range: add an item to a duty and the Work moves with it."""
        original = prompts.DUTIES["document"]
        try:
            prompts.DUTIES["document"] = original + "8. **Extra.** An eighth item.\n"
            self.assertIn("duty items 1-8 of ", self.work("document"))
        finally:
            prompts.DUTIES["document"] = original
        self.assertIn("duty items 1-7 of ", self.work("document"))

    def test_the_check_is_named_in_the_work_as_the_callback_with_a_new_verb_not_as_a_command(self):
        """The contract names no install path, so the Work names the callback with `check` in place of `complete`
        (``prompts.CHECK_HOW``), not a command."""
        for stage in ("plan", "step-plan", "test-spec", "test"):
            with self.subTest(stage=stage):
                work = " ".join(self.work(stage).split())
                self.assertIn("then run the callback with `check` in place of `complete` and fix each refusal until the "
                              "check says yes", work)
                self.assertNotIn("python3", work)
        self.assertIn("(it runs the base run, the candidate run and the mutation check without counting)",
                      " ".join(self.work("test").split()))
        self.assertIn("a lint finding or a refusal from the check", loops.REPEAT["test"])
        for stage in ("document", "implement", "reflect-and-revise", "validate-existing"):
            self.assertNotIn(prompts.CHECK_HOW, self.work(stage), stage)

    def test_only_an_inner_packet_names_the_check_and_the_callback_line_invites_no_dry_run(self):
        """D3 (phases B and C plan, P8): in arm A every outer complete followed a dry run the callback line invited
        ("adding only --check-only to test before it accepts"); an outer callback is its own check.  The line no longer
        invites one, an outer packet names no check, and `complete --check-only` is a usage error."""
        self.assertNotIn("check", prompts.CALLBACK_REASON)
        with tempfile.TemporaryDirectory(prefix="shiploop-outer-check-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            run = Path(temp).resolve() / "run"
            run.mkdir()
            nav.save(run, nav.new_state(str(repo), "Build a thing.", delegation="inline"))
            env = {**__import__("os").environ, "SHIPLOOP_PROGRESS": "off"}
            cli = [sys.executable, "-B", str(ROOT / "skills/shiploop/scripts/shiploop")]
            printed = subprocess.run([*cli, "next", "--run-dir", str(run)], capture_output=True, text=True, env=env)
            self.assertTrue(callback_argv(printed.stdout))
            self.assertNotIn(prompts.CHECK_HOW, printed.stdout)
            action = nav.current_action(store.read_record(run / "state.md"))["id"]
            flag = subprocess.run([*cli, "complete", "--run-dir", str(run), "--action", action, "--check-only"],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(flag.returncode, 2)
            self.assertIn("unrecognized arguments: --check-only", flag.stderr)

    def test_the_printed_check_command_runs_the_gates_and_completes_nothing(self):
        """Paired with the behaviour the sentence describes: an inner packet's Checked-by line says to run the callback
        with `check` in place of `complete`, which runs the stage's gates without completing the action."""
        with tempfile.TemporaryDirectory(prefix="shiploop-check-callback-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            run = Path(temp).resolve() / "run"
            run.mkdir()
            state = nav.new_state(str(repo), "Build a thing.", delegation="inline")
            while nav.current_stage(state) != "document":
                here, action = nav.current_stage(state), nav.current_action(state)["id"]
                extra = ({"work_items": [{"id": "W1", "title": "one", "context": "c"}]} if here == "plan" else
                         {"steps": [{"id": "S1", "task": "Make it."}]} if here == "step-plan" else {})
                state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic", **extra})
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, action, {"summary": "Synthetic review"})
            nav.save(run, state)
            action = nav.current_action(state)["id"]
            printed = subprocess.run([sys.executable, "-B", str(ROOT / "skills/shiploop/scripts/shiploop"), "next",
                                      "--run-dir", str(run)], capture_output=True, text=True,
                                     env={**__import__("os").environ, "SHIPLOOP_PROGRESS": "off"})
            command = callback_argv(printed.stdout)
            result = callback_result_path(printed.stdout)  # the label names it; the command has no --result flag
            result.parent.mkdir(parents=True, exist_ok=True)
            result.write_text("```shiploop-state\n" + json.dumps({"outcome": "done", "summary": "Docs updated.",
                              "headline": "Docs updated.", "evidence_refs": [str(loops.receipt_path(run, action))],
                              "assumptions": [], "knowledge": fx.KNOWLEDGE_NONE})
                              + "\n```\n")
            packet_text = (run / "packets" / (action + ".md")).read_text()
            checked_by = next(line for line in packet_text.splitlines() if line.startswith("Checked by: "))
            self.assertIn(prompts.CHECK_HOW, checked_by)
            check = [*command[:command.index("complete")], "check", *command[command.index("complete") + 1:]]
            checked = subprocess.run(check, capture_output=True, text=True,
                                     env={**__import__("os").environ, "SHIPLOOP_PROGRESS": "off"})
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            self.assertIn("ShipLoop check: the check says yes for document: every script gate accepts this result", checked.stdout)
            self.assertEqual(nav.current_action(store.read_record(run / "state.md"))["id"], action)  # not completed


class OneStepRunTests(unittest.TestCase):
    """loops.one_step_run (efficiency plan U16, row VR-2): the one-step one-item fact reflect-and-revise's short duties rest on,
    proved from state alone."""

    @staticmethod
    def state(items: int, steps, implements: int = 1, plan_done: bool = True) -> dict:
        history = [{"action": "sp", "stage": "step-plan", "workitem": "W1", "outcome": "done"}]
        history += [{"action": "i" + str(n), "stage": "implement", "workitem": "W1", "outcome": "done"}
                    for n in range(implements)]
        plan = {"outcome": "done" if plan_done else "send-back"}
        if steps is not None:
            plan["steps"] = [{"id": "S" + str(n + 1)} for n in range(steps)]
        return {"work_items": [{"id": "W" + str(n + 1)} for n in range(items)], "history": history,
                "accepted": {"sp": plan}}

    def test_one_item_with_one_step_is_the_fact(self) -> None:
        self.assertEqual(loops.one_step_run(self.state(1, 1)), "W1")

    def test_several_items_several_steps_or_no_accepted_plan_are_not(self) -> None:
        self.assertIsNone(loops.one_step_run(self.state(2, 1)))   # a pending or completed second item
        self.assertIsNone(loops.one_step_run(self.state(1, 2)))
        self.assertIsNone(loops.one_step_run(self.state(1, 2, implements=1)))  # ask-agent builds both steps in one action
        self.assertIsNone(loops.one_step_run(self.state(1, 1, plan_done=False)))
        self.assertIsNone(loops.one_step_run({"work_items": [], "history": [], "accepted": {}}))

    def test_a_plan_without_steps_counts_its_implement_actions(self) -> None:
        self.assertEqual(loops.one_step_run(self.state(1, None, implements=1)), "W1")
        self.assertIsNone(loops.one_step_run(self.state(1, None, implements=2)))


class DoneReportCloseoutTests(unittest.TestCase):
    """Auto-writing `<action>-done.json` on passing `shiploop check` and explicit non-TTY stdin guidance."""

    def test_result_lines_name_done_json_and_warn_against_bare_done_argv(self):
        for line in (loops.RESULT_LINE, loops.RESUME_RESULT_LINE):
            self.assertIn("-done.json", line)
            self.assertIn("`< <Receipt dir>/<action>-done.json` — never bare done_argv without stdin", line)
            self.assertNotIn("`< <Receipt dir>/<action>-done.json` or `<<'EOF'", line)
            self.assertIn("For send-back or blocked, report the loop blocked (passing JSON on stdin via `<<'EOF' ... EOF`)",
                          line)
            self.assertIn("never bare done_argv without stdin", line)
            self.assertIn("never write or edit that file yourself", line)
            self.assertIn("close in two commands", line)
            self.assertIn("run the callback above standalone", line)
            self.assertIn("or with `&&` after any command", line)
            self.assertIn("The Until Loop runtime deletes its own temporary state file (`innerloop-*.json`) on completion", line)
            self.assertIn("never run `rm` on or edit loop state files", line)
            self.assertNotIn("close with one shell command", line)

    def test_result_lines_state_loops_ownership_and_scope_the_report_fields(self):
        """hello-c1 (2026-12-08, LR-20261207-c358f4): after a compaction the model held only the packet, whose result
        line said "your satisfied done report on stdin" and ended with unscoped "Done-report fields", while the
        loops/ ownership rule sat only in the contract's authority, which the runtime spilled out of its stdout.  It
        saved its own `<action>-report.json` under loops/.  The result line now carries the rule itself (S-1, S-6),
        says `check` writes the done report for outcome done, and scopes the fields to a report passed inline."""
        for line in (loops.RESULT_LINE, loops.RESUME_RESULT_LINE):
            with self.subTest(line=line[:40]):
                self.assertIn(loops.LOOP_OWNERSHIP, line)
                self.assertEqual(line.count(loops.LOOP_OWNERSHIP), 1)
                self.assertIn("its stdin the done report `check` wrote", line)
                self.assertIn("write no done report of your own", line)
                self.assertNotIn("your satisfied done report", line)
                self.assertNotIn("Done-report fields", line)
        self.assertTrue(loops.REPORT_FIELDS.startswith(
            "Fields of a done report you pass yourself (send-back, blocked, or an iteration not yet satisfied; for "
            "outcome done, `check` writes it), inline on stdin and never saved as a file: "))
        # The contract keeps the same ownership sentence, so a contract rebuilt for a run already in flight still
        # equals the one its receipt holds.
        self.assertEqual(loops.LOOP_OWNERSHIP, "Never create, edit, or delete files in the run's loops/ directory "
                                               "(script-owned; shiploop check writes <action>-done.json on pass).")

    def test_write_done_report_closes_real_until_loop_via_stdin_redirection(self):
        with tempfile.TemporaryDirectory(prefix="shiploop-done-report-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            run = Path(temp).resolve() / "run"
            run.mkdir()
            state = nav.new_state(str(repo), "Build a thing.", delegation="inline")
            while nav.current_stage(state) != "document":
                here, action = nav.current_stage(state), nav.current_action(state)["id"]
                extra = ({"work_items": [{"id": "W1", "title": "one", "context": "c"}]} if here == "plan" else
                         {"steps": [{"id": "S1", "task": "Make it."}]} if here == "step-plan" else {})
                state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic", **extra})
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, action, {"summary": "Synthetic review"})
            nav.save(run, state)
            action = nav.current_action(state)["id"]
            for rel, text in loops.contract_writes(run, state).items():
                target = run / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
            contract_file = run / loops.contract_path(action)
            receipt = loops.receipt_path(run, action)
            runtime_cli = loops.runtime(state)["runtime_cli"]
            with contract_file.open("rb") as contract_fh:
                started = subprocess.run(
                    [sys.executable, "-B", runtime_cli, "start", "--receipt", str(receipt),
                     "--directory", str(receipt.parent)],
                    stdin=contract_fh, capture_output=True, text=True, check=True,
                )
            packet = json.loads(started.stdout)
            done_path = loops.write_done_report(run, action, {
                "outcome": "done", "headline": "Docs verified.", "summary": "Updated README.",
                "evidence_refs": [str(receipt)],
            })
            self.assertEqual(done_path, run / loops.done_report_path(action))
            with done_path.open("rb") as fh:
                closed = subprocess.run([str(part) for part in packet["done_argv"]],
                                        stdin=fh, capture_output=True, text=True, check=True)
            terminal = json.loads(closed.stdout)
            self.assertEqual(terminal["status"], "complete")

    def test_shiploop_check_writes_done_report_only_when_check_passes(self):
        with tempfile.TemporaryDirectory(prefix="shiploop-check-done-report-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            run = Path(temp).resolve() / "run"
            run.mkdir()
            state = nav.new_state(str(repo), "Build a thing.", delegation="inline")
            while nav.current_stage(state) != "document":
                here, action = nav.current_stage(state), nav.current_action(state)["id"]
                extra = ({"work_items": [{"id": "W1", "title": "one", "context": "c"}]} if here == "plan" else
                         {"steps": [{"id": "S1", "task": "Make it."}]} if here == "step-plan" else {})
                state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic", **extra})
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, action, {"summary": "Synthetic review"})
            nav.save(run, state)
            action = nav.current_action(state)["id"]
            env = {**os.environ, "SHIPLOOP_PROGRESS": "off"}
            printed = subprocess.run([sys.executable, "-B", str(ROOT / "skills/shiploop/scripts/shiploop"), "next",
                                      "--run-dir", str(run)], capture_output=True, text=True, env=env, check=True)
            command = callback_argv(printed.stdout)
            check_cmd = [*command[:command.index("complete")], "check", *command[command.index("complete") + 1:]]
            result = callback_result_path(printed.stdout)
            result.parent.mkdir(parents=True, exist_ok=True)
            done_path = run / loops.done_report_path(action)
            # Refused check must not write <action>-done.json.
            result.write_text("```shiploop-state\n" + json.dumps({"outcome": "done"}) + "\n```\n")
            refused = subprocess.run(check_cmd, capture_output=True, text=True, env=env)
            self.assertEqual(refused.returncode, 2)
            self.assertFalse(done_path.exists())
            self.assertIn(loops.LOOP_OWNERSHIP, refused.stderr)
            self.assertIn("Lost context? Run ", refused.stderr)
            self.assertIn(" next --run-dir ", refused.stderr)
            # Passing check writes <action>-done.json and prints its redirection hint.
            result.write_text("```shiploop-state\n" + json.dumps({
                "outcome": "done", "summary": "Docs updated.", "headline": "Docs updated.",
                "evidence_refs": [str(loops.receipt_path(run, action))], "assumptions": [],
                "knowledge": fx.KNOWLEDGE_NONE,
            }) + "\n```\n")
            passed = subprocess.run(check_cmd, capture_output=True, text=True, env=env)
            self.assertEqual(passed.returncode, 0, passed.stdout + passed.stderr)
            self.assertTrue(done_path.is_file())
            self.assertIn("Loop done report written: " + str(done_path), passed.stdout)


class InnerStageResultShapeTests(unittest.TestCase):
    """D-INNER-STAGE-WRAPPER-SHADOWING: stored-record wrapper and Mapping shape diagnostics run before
    ``loops.check_outcome`` on inner stages for both ``check`` and ``complete``."""

    def test_inner_stage_check_and_complete_surface_wrapper_and_shape_diagnostics(self):
        import shiploop_check

        with tempfile.TemporaryDirectory(prefix="shiploop-inner-shape-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            run = Path(temp).resolve() / "run"
            run.mkdir()
            state = nav.new_state(str(repo), "Build a thing.", delegation="inline")
            while nav.current_stage(state) != "test-spec":
                here, action = nav.current_stage(state), nav.current_action(state)["id"]
                extra = ({"work_items": [{"id": "W1", "title": "one", "context": "c"}]} if here == "plan" else
                         {"steps": [{"id": "S1", "task": "Make it."}]} if here == "step-plan" else {})
                state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic", **extra})
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, action, {"summary": "Synthetic review"})
            nav.save(run, state)
            action = nav.current_action(state)["id"]
            env = {**os.environ, "SHIPLOOP_PROGRESS": "off"}
            printed = subprocess.run([sys.executable, "-B", str(ROOT / "skills/shiploop/scripts/shiploop"), "next",
                                      "--run-dir", str(run)], capture_output=True, text=True, env=env, check=True)
            complete_cmd = callback_argv(printed.stdout)
            check_cmd = [*complete_cmd[:complete_cmd.index("complete")], "check",
                         *complete_cmd[complete_cmd.index("complete") + 1:]]
            result_path = callback_result_path(printed.stdout)
            result_path.parent.mkdir(parents=True, exist_ok=True)
            answer_file = run / shiploop_check.answer_path(action)

            wrapped = {"action": action, "stage": "test-spec",
                       "result": {"outcome": "done", "summary": "Wrapped stored record."}}
            cases = [
                ("wrapped", wrapped, "stored-record wrapper"),
                ("missing-outcome", {"summary": "Missing outcome."}, "result requires outcome and summary"),
                ("non-object", ["not", "an", "object"], "result must be an object"),
                ("disallowed-outcome", {"outcome": "add-work", "summary": "Not allowed here."},
                 "test-spec accepts only done, blocked, send-back; the bound Until Loop repeats the work, not the "
                 "graph (got outcome 'add-work')"),
            ]
            for label, payload, expected in cases:
                with self.subTest(case=label):
                    result_path.write_text("```shiploop-state\n" + json.dumps(payload) + "\n```\n",
                                           encoding="utf-8")
                    for verb, argv in (("check", check_cmd), ("complete", complete_cmd)):
                        res = subprocess.run(argv, capture_output=True, text=True, env=env)
                        output = res.stdout + res.stderr
                        self.assertEqual(res.returncode, 2, (label, verb, output))
                        self.assertIn(expected, output, (label, verb, output))
                        if label != "disallowed-outcome":
                            self.assertNotIn("the bound Until Loop repeats the work", output)
                    saved_answer = store.read_record(answer_file)
                    self.assertEqual(saved_answer["answer"], "no")
                    self.assertIn(expected, saved_answer["reason"])


if __name__ == "__main__":
    unittest.main()
