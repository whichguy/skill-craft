#!/usr/bin/env python3
"""Hermetic tests for the plan assumption-list gate.

The pure graph functions only validate the field's shape; the CLI submission
gates require it on a done plan, route open entries to real work items and
require evidence files to exist.
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "skills/shiploop"
sys.path.insert(0, str(PACKAGE / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shiploop_assumptions as assumptions  # noqa: E402
import shiploop_inner_fixture as inner_fixture  # noqa: E402
import shiploop_loop_support as loop_support  # noqa: E402
import shiploop_navigator as nav  # noqa: E402
import shiploop_store as store  # noqa: E402

CORE = types.SimpleNamespace(PACKAGE_ROOT=PACKAGE, REF_DIR=PACKAGE / "references")
DONE = {"outcome": "done", "summary": "Synthetic declaration; no work executed."}
AWAITING = {"kind": "answer", "question": "Which plan should the run follow?", "no_default": "Only the owner decides."}
IMPROVE = {"summary": "Synthetic Improve.", "review_refs": ["synthetic://r"],
           "check_refs": ["synthetic://c"]}


def evidenced(ident: str, ref: str) -> dict:
    return {"id": ident, "assumption": "It holds.", "disposition": "evidenced", "evidence": [ref]}


def probed(ident: str, ref: str) -> dict:
    return {"id": ident, "assumption": "It holds.", "disposition": "probed",
            "check": "run the probe", "evidence": [ref]}


def open_row(ident: str, due: str) -> dict:
    """An open row due at a work item (the plan's ``due_item``, W<n>) or at a later stage (``due_stage``)."""
    key = "due_item" if due[:1] == "W" and due[1:].isdigit() else "due_stage"
    return {"id": ident, "assumption": "It holds.", "disposition": "open",
            "settle": "call the service", "reason": "no access here", key: due}


class ShapeTests(unittest.TestCase):
    def refused(self, value, stage="plan") -> str:
        with self.assertRaises(assumptions.AssumptionError) as caught:
            assumptions.canonical(value, stage)
        return str(caught.exception)

    def test_missing_list_is_refused_and_empty_list_is_valid(self):
        self.assertIn("requires assumptions", self.refused(None))
        self.assertEqual(assumptions.canonical([], "plan"), [])

    def test_each_disposition_needs_exactly_its_fields(self):
        self.assertIn("disposition must be one of", self.refused(
            [{"id": "A1", "assumption": "x", "disposition": "maybe"}]))
        row = open_row("A1", "W1")
        del row["reason"]
        self.assertIn("needs exactly due_item, reason, settle", self.refused([row]))
        row = evidenced("A1", "https://example.test/doc")
        row["check"] = "extra"
        self.assertIn("needs exactly evidence", self.refused([row]))
        self.assertIn("evidence must be a nonempty list", self.refused(
            [{"id": "A1", "assumption": "x", "disposition": "evidenced", "evidence": []}]))

    def test_duplicate_and_unsafe_ids_are_refused(self):
        row = evidenced("A1", "https://example.test/doc")
        self.assertIn("listed twice", self.refused([row, dict(row)]))
        self.assertIn("short identifier", self.refused([evidenced("1 bad", "https://x.test")]))

    def test_open_entries_must_name_a_work_item_in_the_queue(self):
        with self.assertRaisesRegex(assumptions.AssumptionError, "not a work item"):
            assumptions.check_due_items([open_row("A1", "W9")], {"W1"})
        assumptions.check_due_items([open_row("A1", "W1"), evidenced("A2", "https://x.test")],
                                    {"W1"})

    def test_files_must_exist_and_a_probe_must_cite_saved_output(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "probe.txt"
            empty = Path(temp) / "empty.txt"
            empty.touch()
            with self.assertRaisesRegex(assumptions.AssumptionError, "does not exist"):
                assumptions.check_files([evidenced("A1", str(output))])
            with self.assertRaisesRegex(assumptions.AssumptionError, "absolute path or a URL"):
                assumptions.check_files([evidenced("A1", "notes/probe.txt")])
            for ref in ("https://x.test/log", str(empty)):
                with self.assertRaisesRegex(assumptions.AssumptionError, "cites no captured output"):
                    assumptions.check_files([probed("A1", ref)])
            output.write_text("observed 200\n")
            assumptions.check_files([probed("A1", str(output)),
                                     evidenced("A2", "https://x.test/doc")])

    def test_local_evidence_suffix_stripping_and_shared_parser(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            spec = base / "spec.md"
            spec.write_text("# Spec\n")
            code = base / "file.py"
            code.write_text("x = 1\n")
            test_file = base / "test_x.py"
            test_file.write_text("def test_y(): pass\n")
            empty = base / "empty.txt"
            empty.touch()
            sub_dir = base / "sub"
            sub_dir.mkdir()
            hash_dir = base / "c#"
            hash_dir.mkdir()
            literal_hash = hash_dir / "probe.txt"
            literal_hash.write_text("ok\n")

            # 1. evidenced accepts existing local files with #anchor, :line, :line:col, and ::symbol.
            assumptions.check_files([
                evidenced("A1", f"{spec}#r-1-greeting"),
                evidenced("A2", f"{code}:12"),
                evidenced("A3", f"{code}:12:4"),
                evidenced("A4", f"{test_file}::Class::test_y"),
            ])

            # 2. probed accepts non-empty regular files with #anchor or :line, and refuses empty files or directories.
            assumptions.check_files([
                probed("P1", f"{spec}#probe-out"),
                probed("P2", f"{code}:1"),
            ])
            for bad_probe in (f"{empty}#sec", f"{empty}:1", f"{sub_dir}#sec", f"{sub_dir}:1"):
                with self.assertRaisesRegex(assumptions.AssumptionError, "cites no captured output"):
                    assumptions.check_files([probed("P_BAD", bad_probe)])

            # 3. Missing files with suffixes are refused.
            missing = base / "missing.md"
            for suffix in ("#r-1", ":12", ":12:4", "::Class::test_y"):
                with self.assertRaisesRegex(assumptions.AssumptionError, "does not exist"):
                    assumptions.check_files([evidenced("M1", f"{missing}{suffix}")])

            # 4. Root-only suffixed locators never resolve to '/'.
            for root_ref in ("/#section", "/::test", "/:12"):
                with self.assertRaisesRegex(assumptions.AssumptionError, "does not exist"):
                    assumptions.check_files([evidenced("R1", root_ref)])

            # 5. Relative suffixed locators and bare suffixes fail absolute-path check.
            for rel_ref in ("notes/spec.md#r-1", "#section", "::test", ":12"):
                with self.assertRaisesRegex(assumptions.AssumptionError, "absolute path or a URL"):
                    assumptions.check_files([evidenced("REL1", rel_ref)])

            # 6. Literal existing paths containing '#' resolve directly.
            assumptions.check_files([
                evidenced("H1", str(literal_hash)),
                probed("H2", str(literal_hash)),
            ])

            # 7. Shared pattern identity and evidence_refs parity via _check_submitted_evidence.
            self.assertIs(nav._EVIDENCE_SUFFIX, assumptions.EVIDENCE_SUFFIX)
            nav._check_submitted_evidence({
                "outcome": "done",
                "evidence_refs": [f"{spec}#r-1-greeting", str(literal_hash)],
            })
            with self.assertRaisesRegex(nav.NavigatorError, "evidence_refs cite files that do not exist"):
                nav._check_submitted_evidence({
                    "outcome": "done",
                    "evidence_refs": ["/#section"],
                })

    def test_navigator_allows_the_field_only_on_a_done_plan(self):
        # A done result at another stage keeps the stage sentence; a blocked result at plan is refused for carrying a
        # done-only field (the refusal names the field and says to delete it).
        # Since the consumer contract (X10) the open-item stages after plan carry the list too; the sentence names them all.
        allowed = ("only on a done document, plan, reflect-and-revise, release-plan, release-verify, system-test, "
                   "system-test-author, test, test-spec, test-strategy")
        for stage, outcome, message in (("research", "done", allowed), ("spec", "done", allowed),
                                        ("implement", "done", allowed),
                                        ("plan", "blocked", "a blocked result does not carry assumptions")):
            extra = {"awaiting": AWAITING} if outcome == "blocked" else {}
            with self.assertRaisesRegex(nav.NavigatorError, message):
                nav._canonical_result(dict(DONE, outcome=outcome, assumptions=[], **extra), stage=stage)
        # Pure graph functions validate a present list but do not require one.
        self.assertNotIn("assumptions", nav._canonical_result(DONE, stage="plan"))


class GateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.run_dir = self.base / "run"
        self.run_dir.mkdir()
        self.output = self.base / "probe.txt"
        self.output.write_text("observed 200\n")
        state = nav.new_state(str(self.repo), "Assumption fixture.", improve_skill="",
                              lint_option="off")
        nav.save(self.run_dir, state)
        state = self.state()
        while nav.current_stage(state) != "plan":
            action = nav.current_action(state)["id"]
            state = nav.apply(state, action, DONE)
            if state.get("active_improve"):
                state = nav.finish_improve(state, action, IMPROVE)
        nav.save(self.run_dir, state)

    def state(self) -> dict:
        return store.read_record(self.run_dir / "state.md")

    def complete(self, result: dict) -> None:
        state = self.state()
        action = nav.current_action(state)["id"]
        if (nav.current_stage(state) == "plan" and result.get("outcome") == "done"
                and "concerns" not in result):
            queue = result.get("work_items", state["work_items"])
            result = dict(result, concerns=inner_fixture.no_concerns_map(
                row["id"] for row in queue if isinstance(row, dict)))
        if nav.current_stage(state) == "plan":
            result = inner_fixture.fixture_follows(state, result)   # F3: every primary requirement has a work item
            if result.get("outcome") == "done":
                result = loop_support.with_receipt(result, loop_support.finish_loop(self.run_dir))
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        store.write_record(path, result)
        with contextlib.redirect_stdout(io.StringIO()):
            nav.dispatch(CORE, self.run_dir, state, types.SimpleNamespace(
                command="complete", action=action, result=str(path)))

    def test_research_submits_without_a_list(self):
        state = nav.new_state(str(self.repo), "Research fixture.", improve_skill="",
                              lint_option="off")
        while nav.current_stage(state) != "research":
            state = nav.apply(state, nav.current_action(state)["id"], DONE)
        nav.save(self.run_dir, state)
        self.complete(DONE)
        self.assertEqual(nav.current_stage(self.state()), "spec")

    def test_plan_gate_refuses_bad_lists_and_parks_a_complete_one(self):
        items = [{"id": "W1", "title": "First item", "context": "..."}]
        with self.assertRaisesRegex(nav.NavigatorError, "requires assumptions"):
            self.complete(dict(DONE, work_items=items))
        with self.assertRaisesRegex(nav.NavigatorError, "does not exist"):
            self.complete(dict(DONE, work_items=items,
                               assumptions=[probed("A1", str(self.base / "gone.txt"))]))
        with self.assertRaisesRegex(nav.NavigatorError, "not a work item"):
            self.complete(dict(DONE, work_items=items, assumptions=[open_row("A1", "W2")]))
        self.assertIsNone(self.state().get("active_improve"))
        rows = [probed("A1", str(self.output)), open_row("A2", "W1")]
        self.complete(dict(DONE, work_items=items, assumptions=rows))
        child = self.state()["active_improve"]
        self.assertEqual(child["stage"], "plan")
        self.assertEqual([row["id"] for row in child["seed_result"]["assumptions"]], ["A1", "A2"])

    def test_non_done_plan_needs_no_list(self):
        self.complete(dict(DONE, outcome="blocked", awaiting=AWAITING))
        self.assertEqual(nav.current_stage(self.state()), "plan")
        self.assertEqual(self.state()["status"], "blocked")

    def test_plan_gate_accepts_suffixed_local_evidence_locators(self):
        spec_file = self.repo / "docs" / "shiploop" / "spec.md"
        spec_file.parent.mkdir(parents=True, exist_ok=True)
        spec_file.write_text("# Spec\n\n## R-1 Greeting\n")
        items = [{"id": "W1", "title": "First item", "context": "..."}]
        rows = [
            evidenced("A1", f"{spec_file}#r-1-greeting"),
            probed("A2", f"{self.output}:1"),
        ]
        self.complete(dict(DONE, work_items=items, assumptions=rows,
                           evidence_refs=[f"{spec_file}#r-1-greeting"]))
        child = self.state()["active_improve"]
        self.assertEqual(child["stage"], "plan")
        self.assertEqual([row["id"] for row in child["seed_result"]["assumptions"]], ["A1", "A2"])


if __name__ == "__main__":
    unittest.main()
