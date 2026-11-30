#!/usr/bin/env python3
"""Step-slice packets, no model: each step case's inner-loop packets, as a cleared model reads them.

For every case in test/shiploop_e2e/step_cases.json, the checkout's navigator walks the run with synthetic results
(packets.offline_packets: the plan's only item is the case's work item, and the step plan records the case's first check
as its test command). Every inner-loop stage, and every Improve packet the item's loop starts, must render:
- naming the case's work item (an Improve packet: the result it reviews);
- with each skill reference it names present on disk;
- with the complete packet preserved in the printed body, even when it passes the legacy threshold.
Each packet that runs the item's tests (test, document) must also name the recorded test command.

Run `python3 test/shiploop_e2e/packets.py --offline <case>` to see sizes, sections and the cross-packet overlap.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/shiploop/scripts"))
sys.path.insert(0, str(ROOT / "test/shiploop_e2e"))
sys.path.insert(0, str(ROOT / "test"))
import packets  # noqa: E402
import shiploop_head_budget as budget  # noqa: E402
import shiploop_loops as loops  # noqa: E402
from shiploop_loop_support import LoopBlock  # noqa: E402
import shiploop_navigator as navigator  # noqa: E402
import shiploop_stage_spec as stage_spec  # noqa: E402
import shiploop_store as store  # noqa: E402
import shiploop_test_layers as layers  # noqa: E402

CASES = {name: case for name, case in json.loads((ROOT / "test/shiploop_e2e/step_cases.json").read_text()).items()
         if not name.startswith("_")}
# The stages whose packets carry the item's recorded test commands to run them: the test stage (its /until-loop
# argument) and document (its Test rerun list: what its own edits could affect, design T §8.2).  Declared here; a test
# below pins them to the stage table's runs.
RUNS_THE_TESTS = ("test", "document")


class StepPacketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.found = {name: packets.offline_packets(case) for name, case in CASES.items()}

    def test_every_inner_stage_renders_once_for_the_one_item(self) -> None:
        for name, found in self.found.items():
            producers = [key.split("-", 1)[1] for key in found if not key.endswith("-improve")]
            with self.subTest(name):
                self.assertEqual(producers, list(stage_spec.INNER))
                self.assertIn("reflect-and-revise-improve", " ".join(found))  # the last item's end review

    def test_each_packet_names_the_case_work_item(self) -> None:
        """A producer packet names the item.  An Improve packet named it only in its status block, which it no longer
        carries (packet review F6, 2026-10-17: the packet before it showed the step, the next one shows the result): it
        names the result it reviews, and its hand-off names the item."""
        for name, found in self.found.items():
            title = CASES[name]["work_item"]["title"]
            for key, text in found.items():
                with self.subTest(case=name, packet=key):
                    if key.endswith("-improve"):
                        self.assertIn(f"| the {key.split('-', 1)[1].removesuffix('-improve')} result", text)
                        self.assertNotIn("=== ShipLoop", text)
                        continue
                    self.assertIn(title, text)

    def test_named_skill_references_exist(self) -> None:
        for name, found in self.found.items():
            for key, text in found.items():
                with self.subTest(case=name, packet=key):
                    self.assertEqual(packets.references(text)["missing"], [])

    def test_a_guide_named_by_the_guides_symbol_counts_and_must_exist(self) -> None:
        """Packets print guides as GUIDES/<file> (2026-10-16): the check expands the symbol, so it still finds a bad one."""
        guides = ROOT / "skills/shiploop/references"
        definition = "KNOWLEDGE = /h (knowledge home) · RUN = /r (run records) · GUIDES = " + str(guides) + " (the skill's guides)"
        found = packets.references(definition + "\nCoding decision guide: GUIDES/coding-guidance.md#select-guidance\n")
        self.assertEqual((found["skill_references"], found["missing"]), (1, []))
        gone = packets.references(definition + "\nCoding decision guide: GUIDES/no-such-guide.md#x\n")
        self.assertEqual(gone["missing"], [str(guides / "no-such-guide.md")])
        self.assertEqual(packets.references("Coding decision guide: GUIDES/coding-guidance.md\n")["skill_references"], 0)
        # The offline packets name guides this way, and the count did not fall when they became symbols (43 before).
        # Verify's packet, which named its own guides, retired with verify (design T §9.1 2b-4c): 41 since.
        # 39 since 2026-11-15 (owner decision): a default run calls no Backchain child, so step-plan and reflect-and-revise no
        # longer name the Backchain audit resource (the caller contract), one reference each.
        named = [packets.references(text)["skill_references"] for text in self.found["node-fix-bug"].values()]
        self.assertGreaterEqual(sum(named), 39, named)

    def test_stages_that_run_the_tests_name_the_recorded_command(self) -> None:
        for name, found in self.found.items():
            command = CASES[name]["checks"][0]
            checked = set()
            for key, text in found.items():
                if key.split("-", 1)[1] in RUNS_THE_TESTS:
                    checked.add(key.split("-", 1)[1])
                    with self.subTest(case=name, packet=key):
                        self.assertIn(command, text)
            self.assertEqual(checked, set(RUNS_THE_TESTS), name)  # a renamed stage cannot leave this checking nothing

    def test_the_stages_that_run_the_tests_are_the_inner_stages_that_run_them_at_done(self) -> None:
        runs = set(stage_spec.with_complete_run("test-loop")) | set(stage_spec.with_complete_run("test-rerun"))
        self.assertEqual(set(RUNS_THE_TESTS), runs & set(stage_spec.INNER))

    def test_each_exit_condition_and_recorded_command_appears_once(self) -> None:
        """Each thing once (owner, 2026-10-11): the /until-loop argument is the one home of the exit conditions and the
        test stage's command list, so no inner producer packet repeats either.

        A condition is counted as its text; a recorded command as its listing ("[<suite>] <command>"), because the
        bare command text can sit inside a rule (the count rule names "node --test" as a runner example).
        """
        for name, found in self.found.items():
            listing = "[focused] " + CASES[name]["checks"][0]
            # Decision 20 (owner 2026-10-18): a bound loop outside loops.ARGUMENT_STAGES prints no argument, so its
            # numbered conditions live only in the Contract file; re-walk the case to rebuild each key's state and
            # read that file's contract back the same way ``loops.contract`` does (a pure function of root and state).
            with tempfile.TemporaryDirectory(prefix="shiploop-step-packets-exit-") as temp:
                run_dir = Path(temp) / "run"
                run_dir.mkdir()
                states = dict(packets._walk(CASES[name], "inline", temp, run_dir))
                for key, text in found.items():
                    if key.endswith("-improve"):
                        continue
                    stage = key.split("-", 1)[1]
                    # The synthetic step plan has no steps, so implement's argument cannot be built: its invoke block
                    # says why and the complete packet keeps the itemised list, still once. A bound loop's packet names its own
                    # start command; the argument (when ARGUMENT_STAGES) is read by the one loop-block parser.
                    block = LoopBlock.find(text)
                    bound = block is not None and " start --receipt " in text
                    argument = bound and stage in loops.ARGUMENT_STAGES
                    with self.subTest(case=name, packet=key):
                        self.assertEqual(navigator.DONE_WHEN_LOOP in text, argument)
                        if bound and not argument:
                            self.assertIn(navigator.DONE_WHEN_LOOP_PACKETS, text)
                            action_id = navigator.current_action(states[key])["id"]
                            contract = loops.contract(run_dir, states[key], action_id)
                            for condition in stage_spec.stage(stage).done_when:
                                self.assertEqual(text.count(condition), 0, condition)
                                self.assertEqual(contract["exit_condition"].count(condition), 1, condition)
                        else:
                            for number, condition in enumerate(stage_spec.stage(stage).done_when, 1):
                                self.assertEqual(text.count(condition), 1, condition)
                                if argument:
                                    self.assertIn(str(number) + ". " + condition, block.exits)
                                else:
                                    self.assertIn("- " + condition + "\n", text)
                        # test lists it in its loop and document in its Test rerun; test-spec gets it once, as the
                        # step plan's hand-off (navigator.CONSUMES, consumer contract section 4).
                        self.assertEqual(text.count(listing), 1 if stage in ("test", "document", "test-spec") else 0)

    def test_the_complete_print_keeps_its_suffix_above_the_legacy_threshold(self) -> None:
        case = CASES["node-fix-bug"]
        with budget.reference_tmpdir():
            with tempfile.TemporaryDirectory(prefix="shiploop-step-packets-") as temp:
                run_dir = Path(temp) / "run"
                run_dir.mkdir()
                state = navigator.new_state(temp, case["prompt"], delegation="inline")
                while navigator.current_stage(state) != "step-plan":
                    action = navigator.current_action(state)["id"]
                    extra = {"work_items": [case["work_item"]]} if navigator.current_stage(state) == "plan" else {}
                    state = navigator.apply(state, action, {"outcome": "done", "summary": "Synthetic", **extra})
                    if state.get("active_improve") is not None:
                        state = navigator.finish_improve(state, action, {"summary": "Synthetic review", "lessons": "x"})
                store.write_record(run_dir / "state.md", state)
                saved = store.read_record(run_dir / "state.md")
                shown = io.StringIO()
                with contextlib.redirect_stdout(shown):
                    full = navigator.emit(None, run_dir, saved)
                # The compatibility measure is intentionally passed here: normal emission must preserve all text even
                # when a caller supplies a custom length function.
                packet_file = navigator.packet_path(run_dir, saved)
                printed = navigator.printed_text(None, run_dir, saved, packet_file, full,
                                                 measure=budget.reference_measure(temp))
                printed_full = navigator.printed_text(None, run_dir, saved, packet_file, full,
                                                      measure=budget.reference_measure(temp), full=True)
        self.assertTrue(shown.getvalue().endswith("\n" + navigator.HEAD_END + "\n"))
        self.assertGreater(len(full), 20_000)
        self.assertLessEqual(len(printed.encode("utf-8")), navigator.ENVELOPE_LIMIT)
        self.assertEqual(shown.getvalue(), printed)
        self.assertIn(f"Full packet: {packet_file} - ", printed)
        self.assertEqual(printed_full, full + navigator.HEAD_END + "\n")
        self.assertIn("Current stage guidance:", printed_full)

    def test_a_large_test_layers_field_keeps_its_field_file_and_complete_packet(self) -> None:
        """No gate bounds test-strategy layers; emission keeps the full packet while the field locator keeps its value."""
        targets = [{"target": "the shared org", "keeps_state": "yes", "base_state_route": "r" * 200}]
        rows: list = []
        while len("\n".join(layers.packet_lines(rows, targets))) <= 3 * layers.LINES_PRINT:
            rows.append({"code": "code " + str(len(rows)) + " " + "c" * 40, "layer": "unit",
                         "harness": "runner " + str(len(rows)) + " " + "h" * 60, "status": "prerequisite",
                         "reason": "r" * 150})
        whole = layers.packet_lines(rows, targets)
        case = CASES["node-fix-bug"]
        for route in ("inline", "ask-agent"):
            with self.subTest(route=route), budget.reference_tmpdir(), \
                    tempfile.TemporaryDirectory(prefix="shiploop-step-packets-") as temp:
                run_dir = Path(temp) / "run"
                run_dir.mkdir()
                state = navigator.new_state(temp, case["prompt"], delegation=route)
                while navigator.current_stage(state) != "step-plan":
                    action = navigator.current_action(state)["id"]
                    stage = navigator.current_stage(state)
                    extra = ({"work_items": [case["work_item"]]} if stage == "plan" else
                             {"test_layers": rows, "targets": targets} if stage == "test-strategy" else {})
                    state = navigator.apply(state, action, {"outcome": "done", "summary": "Synthetic", **extra})
                    if state.get("active_improve") is not None:
                        state = navigator.finish_improve(state, action, {"summary": "Synthetic review", "lessons": "x"})
                store.write_record(run_dir / "state.md", state)
                saved = store.read_record(run_dir / "state.md")
                with contextlib.redirect_stdout(io.StringIO()):
                    full = navigator.emit(None, run_dir, saved)
                packet_file = navigator.packet_path(run_dir, saved)
                printed = navigator.printed_text(None, run_dir, saved, packet_file, full,
                                                 measure=budget.reference_measure(temp))
                printed_full = navigator.printed_text(None, run_dir, saved, packet_file, full,
                                                      measure=budget.reference_measure(temp), full=True)
                self.assertLessEqual(len(printed.encode("utf-8")), navigator.ENVELOPE_LIMIT)
                self.assertIn(f"Full packet: {packet_file} - ", printed)
                self.assertEqual(printed_full, full + navigator.HEAD_END + "\n")
                self.assertIn("Current stage guidance:", printed_full)
                self.assertIn(whole[0], printed_full)  # the leading lines print in full packet
                found = re.search(r"RUN/(fields/\S+-test-layers\.md) holds all " + str(len(whole)) + " whole", full)
                self.assertIsNotNone(found, "the packet names the file that holds every layers line")
                self.assertEqual((run_dir / found.group(1)).read_text(encoding="utf-8"), "\n".join(whole) + "\n")

    def test_offline_report_counts_every_packet(self) -> None:
        report = packets.offline_report("node-add-function", CASES["node-add-function"])
        self.assertEqual(report["totals"]["packets"], len(self.found["node-add-function"]))
        self.assertEqual(report["packets"][0]["repeated_share"], 0.0)  # nothing was sent before the first packet
        self.assertTrue(all(row["chars"] > 0 and row["sections"] for row in report["packets"]))


if __name__ == "__main__":
    unittest.main()
