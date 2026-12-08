#!/usr/bin/env python3
"""Hermetic tests of the Sail dossier's readers of a finished run: the stages a run went back to, read from ShipLoop's
run trace (RUN/trace.jsonl) as the engine writes it, and the tool named beside each script-owned edit."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "test" / "shiploop_e2e"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

from sail_lib import dossier  # noqa: E402

_IDS = iter(range(1, 10_000))


def _action() -> str:
    return f"nav-{next(_IDS):032x}"


def _packet(stage: str, item: str | None = None) -> dict:
    """A `packet` row as shiploop_trace.record_packet writes it: its `stage` is a string."""
    return {"v": 1, "ts": 1796628462.529, "at": "2026-12-07T07:27:42Z", "kind": "packet", "action": _action(),
            "stage": stage, "item": item, "status": "active", "rev": 0, "chars": 18638, "printed": 3800, "whole": False,
            "sha": "8ff9e6d3efa3c4f6", "file": "packets/sent/8ff9e6d3efa3c4f6.md"}


def _complete(before: str, after: str, accepted: list[tuple[str | None, str, str]], *, exit_code: int = 0) -> dict:
    """A `command` row of a `complete` as shiploop_trace.record_command writes it: `stage` is the pair [before, after] and
    each step it accepted is an entry of `accepted` that names its work item under `item`."""
    row = {"v": 1, "ts": 1796628489.124, "at": "2026-12-07T07:28:09Z", "kind": "command", "verb": "complete",
           "action": _action(), "exit": exit_code, "ms": 251, "rev": [0, 1], "stage": [before, after],
           "cursor": [_action(), _action()], "status": "active"}
    if accepted:
        row["accepted"] = [{"action": _action(), "stage": stage, "item": item, "outcome": outcome}
                           for item, stage, outcome in accepted]
    if exit_code:
        row["error"] = "the result has no shiploop-state fence"
    return row


def _write_trace(run: Path, rows: list[dict]) -> Path:
    run.mkdir(parents=True, exist_ok=True)
    (run / "trace.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return run


def _item_build(item: str) -> list[dict]:
    """One work item's planning stages, accepted the way a run accepts them (test-spec and validate-existing together)."""
    return [
        _packet("step-plan", item),
        _complete("improve", "test-spec", [(item, "step-plan", "done")]),
        _complete("test-spec", "implement", [(item, "test-spec", "done"), (item, "validate-existing", "done")]),
    ]


def _step(item: str) -> list[dict]:
    """One step of an item's step plan: implement, test and document, each accepted once."""
    return [
        _packet("implement", item),
        _complete("implement", "test", [(item, "implement", "done")]),
        _complete("test", "document", [(item, "test", "done")]),
        _complete("document", "improve", []),  # the Improve stage runs before the document stage is accepted
        _complete("improve", "implement", [(item, "document", "done")]),
    ]


class ReworkLoopsTest(unittest.TestCase):
    """`_rework_loops` names each (work item, stage) a run went back to and how often that stage was accepted."""

    def rework(self, rows: list[dict]) -> list[dict]:
        with tempfile.TemporaryDirectory() as tmp:
            return dossier._rework_loops(_write_trace(Path(tmp) / "run", rows))

    def test_a_send_back_that_plans_the_item_again_is_counted(self):
        rows = [_complete("intake", "discovery", [(None, "intake", "done")]), *_item_build("W1"),
                _complete("implement", "step-plan", [("W1", "implement", "send-back")]),
                *_item_build("W1"), *_step("W1"),
                _complete("reflect-and-revise", "improve", [("W1", "reflect-and-revise", "done")])]
        self.assertEqual(self.rework(rows), [
            {"workitem": "W1", "stage": "implement", "accepted_visits": 2},
            {"workitem": "W1", "stage": "step-plan", "accepted_visits": 2},
            {"workitem": "W1", "stage": "test-spec", "accepted_visits": 2},
            {"workitem": "W1", "stage": "validate-existing", "accepted_visits": 2},
        ])

    def test_an_outer_stage_accepted_again_after_add_work_is_counted_under_outer(self):
        rows = [*_item_build("W1"), *_step("W1"),
                _complete("system-test-author", "step-plan", [(None, "system-test-author", "add-work")]),
                *_item_build("W2"), *_step("W2"),
                _complete("system-test-author", "improve", []),
                _complete("improve", "system-test", [(None, "system-test-author", "done")])]
        self.assertEqual(self.rework(rows), [{"workitem": "outer", "stage": "system-test-author", "accepted_visits": 2}])

    def test_the_steps_of_one_step_plan_are_not_a_return(self):
        # A two-step plan accepts implement, test and document once per step: each step is new work, not a return.
        rows = [*_item_build("W1"), *_step("W1"), *_step("W1"),
                _complete("reflect-and-revise", "improve", [("W1", "reflect-and-revise", "done")])]
        self.assertEqual(self.rework(rows), [])

    def test_a_send_back_keeps_the_documented_steps_and_counts_only_the_interrupted_one(self):
        # Fix forward: the amended step plan keeps S1, whose document was accepted, and S2 runs again from implement.
        rows = [*_item_build("W1"), *_step("W1"),
                _packet("implement", "W1"),
                _complete("implement", "test", [("W1", "implement", "done")]),
                _complete("test", "step-plan", [("W1", "test", "send-back")]),
                *_item_build("W1"), *_step("W1")]
        found = {(r["workitem"], r["stage"]): r["accepted_visits"] for r in self.rework(rows)}
        self.assertEqual(found, {("W1", "step-plan"): 2, ("W1", "test-spec"): 2, ("W1", "validate-existing"): 2,
                                 ("W1", "implement"): 2, ("W1", "test"): 2})

    def test_a_document_that_replans_the_remaining_steps_starts_new_work(self):
        # A document done with replan_remaining (an outcome of done in the trace) sends the item back to its step plan
        # after S1; S2 is the first run of its step, not a return.
        rows = [*_item_build("W1"), *_step("W1"), *_item_build("W1"), *_step("W1"),
                _complete("reflect-and-revise", "improve", [("W1", "reflect-and-revise", "done")])]
        found = {(r["workitem"], r["stage"]): r["accepted_visits"] for r in self.rework(rows)}
        self.assertEqual(found, {("W1", "step-plan"): 2, ("W1", "test-spec"): 2, ("W1", "validate-existing"): 2})

    def test_a_step_accepted_again_with_no_new_step_plan_is_counted(self):
        # The count does not rest on step-plan acceptances: implement accepted twice with no document between them is
        # one step run twice.
        rows = [*_item_build("W1"),
                _complete("implement", "test", [("W1", "implement", "done")]),
                _complete("test", "implement", [("W1", "test", "send-back")]),
                *_step("W1")]
        found = {(r["workitem"], r["stage"]): r["accepted_visits"] for r in self.rework(rows)}
        self.assertEqual(found, {("W1", "implement"): 2, ("W1", "test"): 2})

    def test_refused_completes_packets_and_other_verbs_accept_nothing(self):
        rows = [*_item_build("W1"),
                _complete("implement", "implement", [], exit_code=2),
                _complete("implement", "implement", [], exit_code=2),
                {**_complete("implement", "implement", []), "verb": "check"},
                _packet("implement", "W1"), _packet("implement", "W1"),
                *_step("W1")]
        self.assertEqual(self.rework(rows), [])

    def test_no_run_folder_or_no_trace_reads_nothing(self):
        self.assertEqual(dossier._rework_loops(None), [])
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(dossier._rework_loops(Path(tmp)), [])


class ScriptOwnedEditSampleTest(unittest.TestCase):
    """The dossier's sample of a script-owned edit names the tool that made it, beside the form fidelity gave it."""

    def test_the_sample_names_the_tool_beside_its_form(self):
        target = "<run>/.shiploop-runs/work-1/run/loops/nav-11b717de31094051af245f035ab86fe5-done.json"
        metrics_data = {"fidelity": {"edits": {"script_owned": [
            {"event": 612, "tool": "write_file", "form": "edit tool", "target": target},
            {"event": 493, "tool": "run_terminal_command", "form": "sed -i", "target": "<run>/state.md"},
        ]}}}
        with tempfile.TemporaryDirectory() as tmp:
            found = dossier.build_dossier(Path(tmp), {"pass": False}, metrics_data)
        signal = next(s for s in found["signals"] if s["signal_id"] == "SIG-OWNERSHIP-SCRIPT-EDIT")
        self.assertEqual(signal["samples"], [f"event=612 write_file (edit tool): {target}",
                                             "event=493 run_terminal_command (sed -i): <run>/state.md"])


if __name__ == "__main__":
    unittest.main()
