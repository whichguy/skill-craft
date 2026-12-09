#!/usr/bin/env python3
"""Run-level execution delegation: inline default for new runs, ask-agent opt-in."""

from pathlib import Path
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import state_home

state_home.isolate()

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "skills/shiploop"
CLI = PACKAGE / "scripts/shiploop"
CARD = ROOT / "skills/improve/SKILL.md"
sys.path.insert(0, str(PACKAGE / "scripts"))
import shiploop_navigator as nav  # noqa: E402
import shiploop_status_hook as hook  # noqa: E402
import shiploop_standalone_improve as standalone  # noqa: E402
import shiploop_navigator_dry_run as dry_run  # noqa: E402
import shiploop_loops as loops  # noqa: E402
import shiploop_prompts as prompts  # noqa: E402
import shiploop_reference as reference  # noqa: E402
import shiploop_stage_spec as stage_spec  # noqa: E402
import shiploop_store as store  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shiploop_packet_view import assert_top_block, callback_argv, callback_line, callback_result_path, head_packet_path  # noqa: E402
from shiploop_improve_route import route_text  # noqa: E402


def _with_packet_file(stdout: str) -> str:
    """Append the full packet's file text when stdout only printed the head.

    An active-state ``emit()`` prints a short head with a ``Full packet:
    <path>`` line and writes the complete packet to that file; a non-active
    print (paused/blocked/halted/done) already carries the full text and has
    no such line, so it passes through unchanged.
    """
    packet_file = head_packet_path(stdout)  # the file a head names; None for a whole print (it holds the file's text)
    if packet_file is not None and packet_file.is_file():
        return stdout + "\n" + packet_file.read_text(encoding="utf-8")
    return stdout

# Instructions that route work to a delegated executor.  Inline packets may
# name Ask Agent only to forbid it, so these are the positive route phrases.
# The header, the owner rule, the pointer to the run's context-index.md and the callback are found by constant and label and
# asserted in order by shiploop_packet_view.assert_top_block (2026-10-17): no line of the top block is addressed by number.


DELEGATED_ROUTE_TEXT = (
    "Prefer a native fresh worker",
    "run the host-selected improve-agent card",
    "ask-agent/consumer-owned-workspace/v1",
    "Workspace route: consumer-owned",
    "Native owner record:",
)
# Design T §9.1 2c-1 retired the chain: no packet of either route binds one, so its phrases are tested absent below
# (``test_no_packet_of_either_route_names_a_chain``), not as ask-agent-only wording.
RETIRED_CHAIN_TEXT = (
    "bind the default parallel mode",
    "Parallel-chain guide:",
    "so the parallel chain can run them together",
    "its own step (`deps` [])",
    "parallel or serial execution graph",
)
# Delegated wording that only bound Improve packets or duties can carry.
BOUND_DELEGATED_TEXT = DELEGATED_ROUTE_TEXT + (
    "dispatch step",
    "every worker",
    "source-bound parent update",
)


def bound_walk(repo, delegation, handoffs=False, started=True):
    """Render every producer and its bound ephemeral Improve packet for one item.

    With ``handoffs`` each Improve packet is followed by a ``handoff`` entry: the file text ShipLoop writes beside the
    opening (everything the improve skill needs, re-cut 2026-10-11), since the packet itself is two instructions.
    ShipLoop binds the card and starts the child at the transition (owner, 2026-10-11); ``started`` stands in for that
    start by leaving a receipt where the runtime would have written one, without running the runtime.  Without it the
    walk renders a child ShipLoop could not start.
    """
    selected = standalone.resolve_skill(str(CARD))
    state = nav.new_state(str(repo), "Synthetic bound walk.", delegation=delegation)
    run = Path(repo).parent / ("run-" + str(delegation))
    run.mkdir()
    packets = []
    while state["status"] == "active":
        stage = nav.current_stage(state)
        action = nav.current_action(state)["id"]
        packets.append((stage, "produce", nav.render(None, run, state)))
        result = {"outcome": "done", "summary": "Synthetic " + stage + " declaration."}
        if stage == "plan":
            result["work_items"] = [{"id": "W1", "title": "Synthetic item"}]
        state = nav.apply(state, action, result)
        child = state.get("active_improve")
        if child is not None:
            state["active_improve"] = standalone.binding(state, action, child["stage"],
                                                         child["seed_result"], selected,
                                                         improve_action=child["improve_action"])
            if started:
                receipt = standalone.receipt_path(state["active_improve"])
                receipt.parent.mkdir(parents=True, exist_ok=True)
                receipt.write_text("{}", encoding="utf-8")
            packets.append((stage, "improve", nav.render(None, run, state)))
            if handoffs:
                packets.append((stage, "handoff", nav.improve_handoff_text(None, run, state)))
            state["active_improve"] = child
            state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
    return packets


def advance(state, target, *, stop_after_apply=False):
    """Walk synthetic producers and Improve receipts until ``target`` is current."""
    while nav.current_stage(state) != target:
        stage = nav.current_stage(state)
        action = nav.current_action(state)["id"]
        result = {"outcome": "done", "summary": "Synthetic " + stage + " declaration."}
        if stage == "plan":
            result["work_items"] = [{"id": "W1", "title": "Synthetic item"}]
        state = nav.apply(state, action, result)
        if state.get("active_improve") is not None:
            state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
    if stop_after_apply:
        action = nav.current_action(state)["id"]
        state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic " + target + "."})
    return state


class DelegationStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="shiploop-delegation-")
        self.addCleanup(self.temp.cleanup)
        self.run = Path(self.temp.name) / "run"
        self.run.mkdir()

    def state(self, delegation="inline"):
        return nav.new_state("/simulation-only/repo", "Synthetic delegation request.",
                             delegation=delegation)

    def render(self, state):
        return nav.render(None, self.run, state)

    def test_every_run_records_delegation_and_a_run_without_it_is_refused(self):
        default = nav.new_state("/r", "Synthetic.")
        self.assertEqual((default["delegation"], nav.delegation(default)), ("inline", "inline"))
        # A run saved before the setting existed is not routed through ask-agent.
        unrecorded = dict(default)
        del unrecorded["delegation"]
        with self.assertRaises(nav.NavigatorError) as caught:
            nav.validate(unrecorded)
        self.assertIn("navigator state has no recorded delegation", str(caught.exception))
        self.assertIn("fresh --run-dir", str(caught.exception))
        for value in ("inline", "agents", "ask-agent"):
            with self.subTest(value=value):
                state = self.state(value)
                self.assertEqual(state["delegation"], value)
                self.assertEqual(nav.delegation(state), value)

    def test_delegation_is_limited_to_known_values(self):
        for value in ("parallel", None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(nav.NavigatorError, "inline, agents or ask-agent"):
                    self.state(value)
        bad = self.state()
        bad["delegation"] = "Inline"
        with self.assertRaisesRegex(nav.NavigatorError, "unsupported delegation"):
            nav.validate(bad)

    def test_inline_continues_in_context_at_every_stage_including_a_new_work_item(self):
        # No packet, script or hook output can clear a host conversation, so a
        # pause for a clear stopped every work item until the user came back.
        state = self.state()
        self.assertTrue(self.render(state).startswith("ShipLoop navigator | intake |"))
        state = advance(state, "step-plan")
        entry = self.render(state)
        # The preamble (two lines since the 2026-10-11 re-cut) says to do this stage here, submit its callback and never
        # clear or hand it off; it no longer names step-plan, because every stage, step-plan included, gets the same
        # line.
        self.assertTrue(entry.startswith(
            "Continue in this context and execute the prompt. Delegation: inline: do this stage here and submit its "
            "callback\nyourself; never clear or hand it off. After lost context, run the Recovery command.\n"))
        self.assertNotIn("Execute the prompt in a fresh context", entry)
        self.assertIn("Pause without consuming the action:", entry)
        # step-plan is a planning-review stage, so completing it starts an
        # actual Improve child.
        # The Improve packet is the two instructions (re-cut 2026-10-11): it opens with its own header, not a prefix.
        improve = self.render(advance(state, "step-plan", stop_after_apply=True))
        # Improve is a stage of its own (owner, 2026-10-11): its header names the stage `improve` and the result.
        self.assertTrue(improve.startswith("ShipLoop navigator | improve | revision "), improve[:80])
        self.assertTrue(improve.splitlines()[0].endswith("| the step-plan result"), improve.splitlines()[0])
        for stage in ("step-plan", "implement", "reflect-and-revise"):
            with self.subTest(stage=stage):
                packet = self.render(advance(state, stage))
                self.assertTrue(packet.startswith("Continue in this context and execute the prompt. Delegation: inline"))
                self.assertIn("never clear or hand it off", packet.split("\n\n", 1)[0])
                self.assertNotIn("Execute the prompt in a fresh context", packet)

    def test_the_step_plan_records_no_execution_graph_on_either_route(self):
        # Design T §9.1 2c-1: the chain is retired, so no route asks the step plan for a graph a chain could run in
        # parallel (live 2026-10-04 had asked for independent changes in separate steps for that).
        for delegation in ("ask-agent", "inline"):
            with self.subTest(delegation=delegation):
                flat = " ".join(self.render(advance(self.state(delegation), "step-plan")).split())
                self.assertIn("11. **Execution graph.** Record none: the steps are issued one at a time.", flat)
                for text in RETIRED_CHAIN_TEXT:
                    self.assertNotIn(text, flat)

    def test_no_packet_of_either_route_names_a_chain(self):
        for delegation in ("ask-agent", "inline"):
            for stage in ("step-plan", "implement"):
                with self.subTest(delegation=delegation, stage=stage):
                    packet = self.render(advance(self.state(delegation), stage))
                    for text in RETIRED_CHAIN_TEXT:
                        self.assertNotIn(text, packet)

    def test_inline_implement_runs_reviewed_steps_directly_without_a_chain(self):
        inline = self.render(advance(self.state(), "implement"))
        self.assertIn("**Inline.** Do the one step of the packet's Step block (task, criteria, Proof, skills; the lint "
                      "command) in this conversation. Bind no chain and dispatch no worker.", " ".join(inline.split()))
        step_plan_state = advance(self.state(), "step-plan")
        step_plan = self.render(step_plan_state)
        flat_plan = " ".join(step_plan.split())
        # Decision 20 (owner 2026-10-18): step-plan is outside loops.ARGUMENT_STAGES, so this exit condition (one of
        # its done_when lines) lives only in the loop's Contract, not the printed packet.
        action_id = nav.current_action(step_plan_state)["id"]
        contract = loops.contract(self.run, step_plan_state, action_id)
        self.assertIn("steps lists every implementation step in the order to do them", contract["exit_condition"])
        self.assertIn("`steps`**: every implementation step in order (one is fine)", flat_plan)
        # The "sole execution directive" sentence became this one in duty 9 (re-cut 2026-10-11).
        self.assertIn("each step's task and criteria stay its only directive", flat_plan)
        for packet in (inline, step_plan):
            for text in DELEGATED_ROUTE_TEXT:
                self.assertNotIn(text, packet)

    def test_no_inline_packet_in_a_full_walk_routes_work_to_a_delegate(self):
        scenarios = dry_run.scenarios()
        report = dry_run.run_scenario("delivery", scenarios["delivery"], delegation="inline")
        self.assertTrue(report["ok"], report.get("error"))
        for event in report["events"]:
            for text in DELEGATED_ROUTE_TEXT:
                self.assertNotIn(text, event["prompt"], (event["from"], text))

    def test_toggle_records_the_setting_once_for_new_actions(self):
        state = self.state()
        switched = nav.set_delegation(state, "ask-agent")
        self.assertEqual((switched["delegation"], switched["revision"]), ("ask-agent", state["revision"] + 1))
        self.assertEqual(nav.set_delegation(switched, "ask-agent"), switched)
        with self.assertRaisesRegex(nav.NavigatorError, "inline, agents or ask-agent"):
            nav.set_delegation(state, "serial")

    def test_switch_never_reroutes_the_pending_action_or_its_improve_checkpoint(self):
        # A native worker may already own this ask-agent producer: it keeps its
        # route. step-plan is a planning-review stage, so it still starts an
        # actual Improve checkpoint on this same held action.
        at_test_author = advance(self.state("ask-agent"), "step-plan")
        action = nav.current_action(at_test_author)["id"]
        switched = nav.set_delegation(at_test_author, "inline")
        self.assertEqual(switched["delegation_hold"], {"action": action, "route": "ask-agent"})
        pending = self.render(switched)
        self.assertEqual(pending.split("\n\n", 1)[0], "Execute the prompt in a fresh context.")
        self.assertIn("Prefer a native fresh worker", pending)
        change = "Delegation change: this action keeps ask-agent; actions issued after it use inline."
        self.assertIn(change, pending)
        # The held-route line never displaces the one legal callback: it follows the callback and the owner rule (plan 6.2).
        lines = pending.splitlines()
        view = assert_top_block(self, lines, require=("pointer", "packet", "callback", "owner"), label="held route")
        callback = view["callback"]
        self.assertLess(view.index("callback"), lines.index(change))
        self.assertTrue(callback.startswith("Callback for this stage"), callback)
        self.assertIn("--action=" + action, callback)
        checkpoint = nav.apply(switched, action, {"outcome": "done", "summary": "Synthetic."})
        held_child = self.render(checkpoint)
        # The re-cut Improve packet is the two instructions plus the status block (2026-10-11): it names no route, so it
        # no longer prints the "Delegation change" line (REPORTED: that line is now only on producer packets).  The hold
        # stays recorded on the state, the parked child is unbound, and its first line is the one legal callback.
        self.assertEqual(checkpoint["delegation_hold"], {"action": action, "route": "ask-agent"})
        lines = held_child.splitlines()
        self.assertTrue(lines[0].startswith("ShipLoop navigator | improve | revision ") and
                        lines[0].endswith("| the step-plan result"), lines[0])
        for text in DELEGATED_ROUTE_TEXT:
            self.assertNotIn(text, held_child)
        callback = assert_top_block(self, lines, label="parked child")["callback"]
        # The parked child is unbound, so its one legal callback is improve-bind, which names the Improve stage's id,
        # never the reviewed action's.
        self.assertTrue(callback.startswith("No Improve card is recorded for this run. Next command (bind the Improve "
                                            "skill's SKILL.md"), callback)
        self.assertIn(" improve-bind ", callback)
        improve_action = checkpoint["active_improve"]["improve_action"]
        self.assertIn("--action=" + improve_action, callback)
        self.assertNotIn("--action=" + action, callback)
        following = nav.finish_improve(checkpoint, action, {"summary": "Synthetic receipt."})
        self.assertTrue(self.render(following).startswith("Continue in this context and execute the prompt."))
        # Switching back before the next action cancels the pending change.
        restored = nav.set_delegation(switched, "ask-agent")
        self.assertNotIn("delegation_hold", restored)
        self.assertEqual(self.render(restored), self.render(dict(at_test_author, revision=restored["revision"])))
        # An Improve-bound current action is safe for the same reason (a chain-bound one was too, until 2c-2 retired it).

    def test_toggle_refuses_terminal_runs(self):
        halted = nav.control(self.state(), "halt", "Synthetic stop.")
        with self.assertRaisesRegex(nav.NavigatorError, "terminal"):
            nav.set_delegation(halted, "ask-agent")
        bad = dict(self.state(), delegation_hold={"action": "x", "route": "inline"})
        with self.assertRaisesRegex(nav.NavigatorError, "invalid delegation hold"):
            nav.validate(bad)


class StepTests(DelegationStateTests):
    """The script, not the host, walks a work item's step plan: one implement packet per step."""

    STEPS = [{"id": "S1", "task": "Add divide() to calc.py.", "paths": ["calc.py"], "proof": "python3 -B -c 'import calc'"},
             {"id": "S2", "task": "Document divide in README.", "paths": ["README.md"], "proof": "grep -q divide README.md"}]

    def at_implement(self, delegation="inline", steps=None):
        state = advance(self.state(delegation), "step-plan")
        action = nav.current_action(state)["id"]
        state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic step plan.",
                                          "steps": steps or self.STEPS})
        if state.get("active_improve") is not None:
            state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
        return advance(state, "implement")

    def done(self, state, summary):
        """Accept the current producer; an Improve child it starts (the step's review after its document) is finished."""
        action = nav.current_action(state)["id"]
        state = nav.apply(state, action, {"outcome": "done", "summary": summary})
        if state.get("active_improve") is not None:
            state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
        return state

    def iteration(self, state, summary):
        """Run the current step's iteration (design T §8): its build accepted with ``summary``, then its test and its
        document, and the review after document finished."""
        state = self.done(state, summary)
        for stage in ("test", "document"):
            self.assertEqual(nav.current_stage(state), stage)
            state = self.done(state, "Synthetic " + stage + " declaration.")
        return state

    def test_a_later_step_is_named_by_its_id_and_the_first_sentence_of_its_task(self):
        """Implement-step fix plan 3.1 (unit W2-B): a later step is named by what it does, its task's first sentence, not
        by the paths it owns (no path fence, the fix plan's D3); the rest of the task is in the step plan's result."""
        steps = [{"id": "S1", "task": "Add divide() to calc.py.", "paths": ["calc.py"]},
                 {"id": "S2", "task": "Document divide in the guide. Give one worked example.",
                  "paths": ["README.md", "docs/guide.md"]},
                 {"id": "S3", "task": "Announce it in the changelog."}]
        packet = self.render(self.at_implement(steps=steps))
        line = next(row for row in packet.splitlines() if row.startswith("Later steps ("))
        self.assertEqual(line, "Later steps (ShipLoop issues each after this one; do not start them): "
                               "S2 Document divide in the guide; S3 Announce it in the changelog")
        for fence in ("README.md", "docs/guide.md", "no paths declared", "worked example"):
            self.assertNotIn(fence, line)

    def test_each_step_packet_carries_its_own_proof_and_no_item_check(self):
        """Chess run 2026-10-17: S1 was given a grep for files only S3 creates, failed, and the send-back (then called revise) merged S1-S3.

        The step Proof replaces 603a709c's interim rule (a check due from the step that finishes its criteria): each step
        packet names the one command its step plan recorded for it, and the item's check rows stay with the test stage.
        """
        steps = [{"id": "S1", "task": "Add the parser.", "criteria": ["C1"], "proof": "python3 -B probe_parser.py"},
                 {"id": "S2", "task": "Add the validator.", "criteria": ["C2"], "proof": "python3 -B probe_validator.py"},
                 {"id": "S3", "task": "Add the report page.", "criteria": ["C3"], "proof": "grep -q report report.html"}]
        commands = [{"command": "make lint", "suite": "check"},
                    {"command": "grep -q report report.html", "suite": "check", "criteria": ["C3"]},
                    {"command": "pytest -v", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1", "C2", "C3"]}]
        state = advance(self.state("inline"), "step-plan")
        action = nav.current_action(state)["id"]
        state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic step plan.", "steps": steps,
                                          "test_commands": commands})
        if state.get("active_improve") is not None:
            state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
        state = advance(state, "implement")
        for number, step in enumerate(steps, 1):
            packet = self.render(state)
            self.assertIn(f"Step S{number} ({number} of 3), the only work for this packet", packet)
            proofs = [line for line in packet.splitlines() if line.lstrip().startswith("Proof (")]
            self.assertEqual(len(proofs), 1, proofs)
            self.assertTrue(proofs[0].endswith("): " + step["proof"]), proofs[0])
            for other in steps:
                if other is not step:
                    self.assertNotIn(other["proof"], packet)  # S3's proof is also an item check row: no other step sees it
            self.assertNotIn("make lint", packet)
            self.assertEqual(nav.test_loop.stage_commands(state, "implement", "W1")[0],
                             [{"command": step["proof"], "suite": "check"}])
            state = self.iteration(state, f"S{number} done.")
        self.assertNotEqual(nav.current_stage(state), "implement")
        self.assertFalse(hasattr(nav, "step_checks"))  # the interim helper is gone (one supported version)

    def test_inline_implement_issues_one_packet_per_step_in_order(self):
        state = self.at_implement()
        first = self.render(state)
        self.assertIn("Step S1 (1 of 2), the only work for this packet: Add divide() to calc.py.", first)
        # A later step is named by its id and the first sentence of its task (implement-step fix plan 3.1).
        self.assertIn("Later steps (ShipLoop issues each after this one; do not start them): S2 Document divide in "
                      "README\n", first)
        self.assertNotIn("one step at a time in dependency order", first)
        first_action = nav.current_action(state)["id"]
        state = self.iteration(state, "divide() added.")   # S1's test, document and review come before S2
        self.assertEqual(nav.current_stage(state), "implement")
        self.assertNotEqual(nav.current_action(state)["id"], first_action)
        second = self.render(state)
        self.assertIn("Step S2 (2 of 2), the only work for this packet: Document divide in README.", second)
        self.assertIn("Accepted step S1: divide() added.", second)
        self.assertNotIn("Later steps", second)
        # Recovery is a re-render of the saved state: the same step comes back.
        self.assertEqual(self.render(nav.loads(nav.dumps(state))) if hasattr(nav, "loads") else second, second)
        state = self.iteration(state, "README documents divide.")
        self.assertNotEqual(nav.current_stage(state), "implement")

    def test_the_snapshot_does_not_list_implement_as_done_while_steps_remain(self):
        # On steps 2..N the Progress snapshot listed implement among the accepted-done stages and dropped it from the
        # pending list beside "Current: implement", which a model that lost its context could read as finished (seen in
        # 3 packets of one checkers run; packet review 2026-10-10, P-implement-1).  The packet no longer prints the
        # snapshot (2026-10-11 dedupe): the status block (status.md, `shiploop status`) is the saved-position display,
        # the packet's one progress block names the stage (packet review F6, 2026-10-17), and report.html keeps the
        # snapshot (nav._progress_lines), so the rule is pinned on each home.
        state = self.at_implement()
        for step, accepted in ((state, 0), (self.iteration(state, "divide() added."), 1)):
            packet = self.render(step)
            self.assertNotIn("Progress snapshot", packet)
            status = nav.status_block(step)
            self.assertIn("Build \u25b6", status)  # the Build group is current, never done, while steps remain
            self.assertNotIn("Build \u2713", status)
            self.assertIn("Next:      implement:", status)
            # Since 2026-11-03 only run boundaries show the narrative, and neither step 1 (after validate-existing)
            # nor step 2 (after step 1) is one: both carry the one-line status line.
            shown = hook.packet_progress(packet)
            self.assertRegex(shown, r"Build (>|\u203a) implement")
            self.assertFalse(shown.startswith(nav.narrative.BEGIN), "a mid-item packet shows the status line")
            snapshot = "\n".join(nav._progress_lines(step))
            self.assertIn("Current: implement", snapshot)
            self.assertIn(f"Current stage implement: in progress ({accepted} of 2 steps accepted)", snapshot)
            self.assertNotRegex(snapshot, r"stages completed \(accepted done\):.*\bimplement\b")
        last = self.iteration(self.iteration(state, "divide() added."), "README documents divide.")
        self.assertNotIn("Current stage implement: in progress", "\n".join(nav._progress_lines(last)))
        # Only the last accepted step makes implement a completed stage.
        self.assertRegex("\n".join(nav._progress_lines(last)), r"stages completed \(accepted done\):.*\bimplement\b")

    def test_a_chain_implement_has_no_step_count_in_the_snapshot(self):
        # The chain runs every step inside its one implement action: there is no per-step acceptance to count.
        self.assertNotIn("Current stage implement: in progress", self.render(self.at_implement("ask-agent")))

    def test_one_step_is_one_implement_packet(self):
        state = self.at_implement(steps=[{"id": "S1", "task": "Make the change."}])
        self.assertIn("Step S1 (1 of 1)", self.render(state))
        self.assertNotEqual(nav.current_stage(self.done(state, "Changed.")), "implement")

    def test_ask_agent_implement_is_issued_once_per_step(self):
        # Design T §9.1 2c-1 (owner G1, 2026-10-29): the ask-agent route builds one step per implement action, in a fresh
        # worker in the shared checkout, and ShipLoop commits each step before the next one starts.
        state = self.at_implement("ask-agent")
        packet = self.render(state)
        self.assertIn("Step S1 (1 of 2)", packet)
        self.assertTrue(packet.startswith("Execute the prompt in a fresh context."))
        flat = " ".join(packet.split())
        self.assertIn("**Worker.** You are the one step's worker in the shared execution checkout.", flat)
        self.assertNotIn("**Inline.**", flat)
        # The step is built, tested and documented before the next one's implement.
        later = self.done(self.done(self.done(state, "Built S1."), "Tested S1."), "Documented S1.")
        self.assertEqual(nav.current_stage(later), "implement")
        self.assertIn("Step S2 (2 of 2)", self.render(later))

    def test_a_sent_back_step_plan_restarts_its_steps(self):
        state = self.done(self.at_implement(), "divide() added.")
        state = nav.apply(state, nav.current_action(state)["id"],
                          {"outcome": "send-back", "summary": "S2 cannot be done as planned."})
        self.assertEqual(nav.current_stage(state), "step-plan")
        action = nav.current_action(state)["id"]
        state = nav.apply(state, action, {"outcome": "done", "summary": "Revised plan.",
                                          "steps": [{"id": "T1", "task": "Do it differently."}]})
        if state.get("active_improve") is not None:
            state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
        state = advance(state, "implement")
        self.assertIn("Step T1 (1 of 1)", self.render(state))

    def test_only_a_done_result_starts_an_improve_child_at_every_reviewed_stage(self):
        """N5: Improve starts only on a done result.  Before it, a blocked result at a planning stage parked an Improve
        child as well; now it blocks the run with none, and the same stage's done result still parks one."""
        wait = {"kind": "answer", "question": "Which of the two?", "no_default": "Both readings are consistent with the request."}
        reviewed = sorted(nav.guidance.PLANNING_REVIEW_STAGES) + ["document", "reflect-and-revise"]
        for stage in reviewed:
            with self.subTest(stage=stage):
                # document: the step's review follows its document stage (rule item, design T §8)
                state = (advance(self.state(), stage) if stage != "document" else
                         self.done(self.done(self.at_implement(steps=self.STEPS[:1]), "Built."), "Tested."))
                action = nav.current_action(state)["id"]
                blocked = nav.apply(state, action, {"outcome": "blocked", "summary": "Needs a decision.", "awaiting": wait})
                self.assertEqual((blocked["status"], blocked.get("active_improve")), ("blocked", None))
                done = {"outcome": "done", "summary": "Synthetic " + stage + " declaration.",
                        **({"work_items": [{"id": "W1", "title": "Synthetic item"}]} if stage == "plan" else {}),
                        **({"steps": self.STEPS} if stage == "step-plan" else {})}
                parked = nav.apply(state, action, done)
                self.assertEqual((parked["status"], (parked.get("active_improve") or {}).get("stage")), ("active", stage))

    def test_step_dependencies_preserve_legacy_plans_and_reject_invalid_edges(self):
        legacy = [{"id": "S1", "task": "First"}, {"id": "S2", "task": "Second"}]
        self.assertEqual(nav._normalise_steps(legacy), legacy)
        declared = [{"id": "S1", "task": "First", "deps": []},
                    {"id": "S2", "task": "Second", "deps": ["S1"]}]
        self.assertEqual(nav._normalise_steps(declared), declared)
        state = self.at_implement(steps=declared)
        nav.validate(state)
        self.assertIn('"deps"', nav._result_template(state, "step-plan"))
        for deps in (["S2"], ["unknown"], ["S1", "S1"], "S1", [7]):
            with self.subTest(deps=deps), self.assertRaises(nav.NavigatorError):
                nav._normalise_steps([declared[0], {"id": "S2", "task": "Second", "deps": deps}])
        with self.assertRaisesRegex(nav.NavigatorError, "earlier steps"):
            nav._normalise_steps([{"id": "S1", "task": "First", "deps": ["S2"]}, declared[1]])

    def test_steps_are_required_and_well_formed(self):
        plan = {"outcome": "done", "summary": "s", "paths": ["calc.py", "README.md"], "test_commands": [],
                "test_commands_na": "synthetic"}
        with self.assertRaisesRegex(nav.NavigatorError, "must list steps"):
            nav._check_submitted_test_commands("step-plan", plan)
        nav._check_submitted_test_commands("step-plan", dict(plan, steps=self.STEPS))
        for steps, message in (([], "nonempty"), ([{"id": "S1"}], "each step is"),
                               ([{"id": "S 1", "task": "t"}], "no spaces"),
                               ([{"id": "S1", "task": "a"}, {"id": "S1", "task": "b"}], "unique")):
            with self.subTest(steps=steps), self.assertRaisesRegex(nav.NavigatorError, message):
                nav._canonical_result(dict(plan, steps=steps), stage="step-plan")
        with self.assertRaisesRegex(nav.NavigatorError, "only on a done step-plan"):
            nav._canonical_result({"outcome": "done", "summary": "s", "steps": self.STEPS}, stage="implement")


class StepBlockTests(unittest.TestCase):
    """One step block on every surface (implement-step fix plan section 3.1, W2-B): the packet file and the printed head
    name the same step, criteria, Proof and locators, and so does the step's Improve hand-off after its document stage
    (rule item, design T §8); the loop closes both the file and the head; the hand-off names the diff base the step began
    from.  A three-step plan in a real Git checkout."""

    CRITERIA = [{"id": "C1", "text": "The parser reads a valid record (R-1)."},
                {"id": "C2", "text": "The validator rejects an empty record (R-2)."},
                {"id": "C3", "text": "The report lists each record (R-3)."}]
    STEPS = [{"id": "S1", "task": "Add the parser. It reads one record per line.", "deps": [], "criteria": ["C1"],
              "proof": "python3 -B -c 'import parser_probe'", "skills": []},
             {"id": "S2", "task": "Add the validator.", "deps": ["S1"], "criteria": ["C2"],
              "proof": "python3 -B -c 'import validator_probe'", "skills": []},
             {"id": "S3", "task": "Add the report page. It lists the records.", "deps": ["S2"], "criteria": ["C3"],
              "proof": "grep -q record report.html", "skills": []}]
    CASES = [{"id": "TC-" + str(n), "criterion": "C" + str(n), "requirement": "R-" + str(n), "oracle": "the spec's example",
              "red": "absent on the base", "green": "present after the step"} for n in (1, 2, 3)]

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="shiploop-step-block-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.repo, self.run = base / "repo", base / "run"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)
        self.run.mkdir()
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        for argv in (["init", "-q"], ["-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-q",
                                      "--allow-empty", "-m", "base"]):
            subprocess.run(["git", "-C", str(self.repo), *argv], env=env, check=True, capture_output=True)

    def capture_base(self) -> None:
        """The item's base, captured as the transition captures it when the item begins and when a step begins."""
        for relative, text in nav.lint.capture_base(self.run, self.repo, "W1").items():
            store.atomic_write_text(self.run / relative, text)

    def at_step(self, number: int = 1) -> dict:
        """The run at implement step ``number``, its entry base captured as the transition captures it."""
        state = nav.new_state(str(self.repo), "Synthetic step-block request.", delegation="inline", lint_option="off")
        while nav.current_stage(state) != "implement":
            stage, action = nav.current_stage(state), nav.current_action(state)["id"]
            result = {"outcome": "done", "summary": "Synthetic " + stage + " declaration."}
            if stage == "plan":
                result["work_items"] = [{"id": "W1", "title": "Read, check and report records"}]
            if stage == "step-plan":
                result.update(steps=self.STEPS, criteria=self.CRITERIA, follows=["R-1", "R-2", "R-3", "AD-1"],
                              paths=["parser.py", "validator.py", "report.html"],
                              test_commands=[{"command": "pytest -v", "suite": "focused", "ids": ["TC-1", "TC-2", "TC-3"],
                                              "criteria": ["C1", "C2", "C3"]}])
            if stage == "test-spec":
                result["test_cases"] = self.CASES
            before = state
            state = nav.apply(state, action, result)
            if state.get("active_improve") is not None:
                state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
            state = nav._step_entry(self.run, before, state)
        self.capture_base()
        for _ in range(number - 1):
            state = self.next_step(state)
        return state

    def next_step(self, state: dict, summary: str = "Step done.") -> dict:
        """Run the current step's iteration as the CLI does (design T §8): its build, test and document accepted, its
        review after document imported, then the next step entered from a recaptured base."""
        before = state
        state = nav.apply(state, nav.current_action(state)["id"], {"outcome": "done", "summary": summary})
        self.assertIsNone(state.get("active_improve"), "a step's build starts no review: its document does")
        for stage in ("test", "document"):
            self.assertEqual(nav.current_stage(state), stage)
            state = nav.apply(state, nav.current_action(state)["id"],
                              {"outcome": "done", "summary": "Synthetic " + stage + " declaration."})
        if state.get("active_improve") is not None:
            state = nav.finish_improve(state, state["active_improve"]["action_id"],
                                       {"summary": "Synthetic receipt; no review claim."})
        self.capture_base()
        return nav._step_entry(self.run, before, state)

    def under_review(self, state: dict) -> dict:
        """``state`` with the step built, tested and documented, and the review after its document bound, its bind
        snapshot written."""
        (self.repo / "parser.py").write_text("def parse(line):\n    return line.split(',')\n")
        state = nav.apply(state, nav.current_action(state)["id"], {"outcome": "done", "summary": "The parser reads a record."})
        state = nav.apply(state, nav.current_action(state)["id"], {"outcome": "done", "summary": "Tests pass."})
        action = nav.current_action(state)["id"]
        waiting = nav.apply(state, action, {"outcome": "done", "summary": "Documented."})
        child = waiting["active_improve"]
        waiting["active_improve"] = standalone.binding(waiting, action, child["stage"], child["seed_result"],
                                                       standalone.resolve_skill(str(CARD)),
                                                       improve_action=child["improve_action"])
        for relative, text in nav.improve_changes.bind_writes(self.run, self.repo, action).items():
            store.atomic_write_text(self.run / relative, text)
        return waiting

    def surfaces(self, state: dict) -> dict:
        """The packet file and head at the step's build, and the step's Improve hand-off after its document stage."""
        path = nav.packet_path(self.run, state)
        return {"file": nav.render(None, self.run, state), "head": nav.packet_head(None, self.run, state, path),
                "handoff": nav.improve_handoff_text(None, self.run, self.under_review(state))}

    @staticmethod
    def step_lines(text: str) -> list[str]:
        lines = text.splitlines()
        start = next(n for n, line in enumerate(lines) if line.startswith("Step S"))
        end = next(n for n in range(start, len(lines)) if lines[n].startswith("Files: ShipLoop commits"))
        return lines[start:end + 1]

    def test_a_step_that_changed_no_file_starts_no_review_and_one_that_did_is_reviewed(self):
        """Advisors panel 2026-10-25, P4, per step (design T §8): chess runs 3 and 5b reviewed reissued steps that changed
        nothing after a send-back three times (one trivial pass each, 327 s). The document entry records whether the
        step changed a file since its base; an unchanged step's document is left out with no review, a changed step's is
        issued and reviewed."""
        state = self.at_step(1)
        for summary in ("Nothing left to change.", "No test to add."):
            state = nav.apply(state, nav.current_action(state)["id"], {"outcome": "done", "summary": summary})
        self.assertEqual(nav.current_stage(state), "document")
        moved = nav._document_entry(self.run, state)
        self.assertIsNone(moved["active_improve"], "S1 changed no file: no review")
        self.assertEqual(nav.current_stage(moved), "implement")   # S2, with no review
        (self.repo / "validator.py").write_text("def valid(record):\n    return bool(record)\n")
        for summary in ("Validator.", "Tests pass."):
            moved = nav.apply(moved, nav.current_action(moved)["id"], {"outcome": "done", "summary": summary})
        entered = nav._document_entry(self.run, moved)
        self.assertIs(nav.current_action(entered)["changed"], True)
        waiting = nav.apply(entered, nav.current_action(entered)["id"], {"outcome": "done", "summary": "Documented."})
        self.assertEqual(waiting["active_improve"]["stage"], "document")

    def test_the_file_the_head_and_the_handoff_print_one_step_block(self):
        """T8: the same Step block (task, criteria by value, dependencies, Proof, later steps) on the file and the head;
        the step's review, after its document stage, prints that step's block too and names the diff base the step began
        from (design T §8); no surface fences the step to paths."""
        state = self.at_step(1)
        texts = self.surfaces(state)
        block = self.step_lines(texts["file"])
        self.assertEqual(block[0], "Step S1 (1 of 3), the only work for this packet: "
                                   "Add the parser. It reads one record per line.")
        self.assertIn("    C1: The parser reads a valid record (R-1).", block)
        self.assertIn("  Proof (ShipLoop runs it from WORKTREE at done; it must exit 0): "
                      + self.STEPS[0]["proof"], block)
        self.assertIn("  Depends on: none", block)
        self.assertIn("Later steps (ShipLoop issues each after this one; do not start them): S2 Add the validator; "
                      "S3 Add the report page", block)
        self.assertEqual(self.step_lines(texts["head"]), block)
        self.assertEqual(self.step_lines(texts["handoff"]), block)
        base = nav.lint.read_base(self.run, "W1")["tree"]
        review = next(line for line in texts["handoff"].splitlines() if line.startswith("Review base"))
        self.assertTrue(review.startswith("Review base (the step's change since it began: its code, its tests and its "
                                          "docs"), review)
        self.assertIn("git -C " + str(self.repo) + " diff " + base + " ", review)
        self.assertIn("This result is one step of the item's step", texts["handoff"])
        last = self.surfaces(self.at_step(3))
        block = self.step_lines(last["file"])
        self.assertEqual(block[0], "Step S3 (3 of 3), the only work for this packet: "
                                   "Add the report page. It lists the records.")
        self.assertEqual(self.step_lines(last["handoff"]), block)
        for name, text in {**texts, "last handoff": last["handoff"]}.items():
            with self.subTest(surface=name):
                self.assertNotIn("Step paths", text)
                self.assertNotIn("(change only these)", text)
                # T8's clutter rule: the Step block replaces the removed `Paths:` line. `Where:` is now the one-line
                # status a non-milestone packet carries (2026-11-03: only run boundaries show the narrative), so it is
                # allowed exactly once, not as a repeated per-step line.
                self.assertNotIn("Paths:", text)
                self.assertLessEqual(text.count("\nWhere: "), 1, "the status line appears at most once")

    def test_a_step_quotes_its_own_criterion_and_cases_and_not_a_later_steps(self):
        """T9: S1's packet and its review quote C1 and its case TC-1, and neither C3's text nor its case; S3's review
        quotes S3's criterion (design T §8: each step is reviewed on its own)."""
        handoff = self.surfaces(self.at_step(3))["handoff"]
        self.assertIn("The report lists each record (R-3).", handoff)
        texts = self.surfaces(self.at_step(1))
        for name, text in texts.items():
            if name == "head":
                continue  # the head is pinned by T8 to the file's block
            with self.subTest(surface=name):
                self.assertIn("The parser reads a valid record (R-1).", text)
                self.assertRegex(text, r"\bTC-1\b")
                self.assertNotIn("The report lists each record", text)
                self.assertNotRegex(text, r"\bTC-3\b")

    def test_the_loop_invocation_closes_the_file_and_the_head_even_when_the_head_is_cut_short(self):
        """T10: the last block of the packet file and of the printed head is the /until-loop invocation; with a head
        budget too small for any optional block the step block and the loop are still there, the loop last."""
        state = self.at_step(2)
        path = nav.packet_path(self.run, state)

        def last_block(text: str) -> str:
            blocks = [chunk for chunk in re.split(r"\n\s*\n", text.replace(nav.HEAD_END, "").strip()) if chunk.strip()]
            return blocks[-1]

        for limit in (nav.HEAD_LIMIT, 9_000):
            with self.subTest(head_limit=limit), mock.patch.object(nav, "HEAD_LIMIT", limit):
                head = nav.packet_head(None, self.run, state, path)
                self.assertTrue(head.endswith("\n" + nav.HEAD_END + "\n"))
                self.assertTrue(last_block(head).startswith(loops.BLOCK_HEADING), last_block(head)[:120])
                self.assertIn("Step S2 (2 of 3), the only work for this packet: Add the validator.", head)
                self.assertIn("Proof (ShipLoop runs it from WORKTREE at done; it must exit 0): "
                              + self.STEPS[1]["proof"], head)
                self.assertIn("Accepted step S1: Step done.", head)
        self.assertTrue(last_block(nav.render(None, self.run, state)).startswith(loops.BLOCK_HEADING))
        self.assertLess(nav.render(None, self.run, state).index("Step S2 (2 of 3)"),
                        nav.render(None, self.run, state).index("Current stage guidance:"))

    def test_the_work_names_the_steps_criteria_requirements_and_decisions_and_exit_one_lists_its_criteria(self):
        """T11: the Work names exactly the step's criteria, the R-<n> they name and the item's AD-<n>, in the owner's D4
        words; exit condition 1 lists the step's criteria."""
        state = self.at_step(2)
        value = loops.contract(self.run, state, nav.current_action(state)["id"])
        work = value["work"]
        self.assertIn("step S2", work)
        self.assertIn("until each criterion assigned to this step is satisfied and none of the others is broken", work)
        self.assertRegex(work, r"\bC2\b")
        self.assertRegex(work, r"\bR-2\b")
        self.assertRegex(work, r"\bAD-1\b")
        for other in ("C1", "C3", "R-1", "R-3"):
            self.assertNotRegex(work, r"\b" + other + r"\b", other)
        first = value["exit_condition"].splitlines()[0]
        self.assertTrue(first.startswith("1. ") and first.endswith("(assigned: C2)"), first)
        # Decision 20 (owner 2026-10-18): implement is outside loops.ARGUMENT_STAGES, so this exit condition line
        # lives only in the Contract (checked above via ``value``); the packet no longer repeats it.
        self.assertNotIn(first, nav.render(None, self.run, state))


class PacketContractTests(DelegationStateTests):
    """Packet fields a fresh inline context needs, pinned on both routes where shared."""

    def test_producer_packets_state_outcomes_and_explicit_commands(self):
        # The test stage: an inner producer that starts no Improve child (verify was this probe until it retired,
        # design T §9.1 2b-4c).
        entry = self.render(advance(self.state(), "test"))
        # The callback leads and is printed once (the "Write the structured result to:" line and the tail's "Call this when
        # done:" callback are gone, 2026-10-11 dedupe); the result contract follows the duties and rules and ends the
        # required text (the print order of the efficiency plan, section 6.1).
        head = entry.split("Current stage guidance:", 1)[0]
        self.assertIn("\nCallback for this stage (run once after its work, with the result written to ", head)
        self.assertEqual(callback_result_path(head).parent.name, "inbox")  # the label names the path; no --result flag
        self.assertFalse([arg for arg in callback_argv(head) if arg.startswith("--result")])
        # U8: the label says why the command is run exactly as printed (no pipe, redirect, ";" or variable).
        self.assertIn(prompts.CALLBACK_REASON, callback_line(head))
        self.assertNotIn("Write the structured result to: ", entry)
        # The four outcomes (run-insights plan N5): done and blocked everywhere, send-back from test-spec through document,
        # add-work at the outer stages; revise, replan and repeat are retired and no packet names them.
        self.assertIn("\nAllowed outcomes: done | blocked | send-back (", entry)
        self.assertLess(entry.index("Current stage guidance:"), entry.index("\nAllowed outcomes: "))
        self.assertNotIn("Call this when done:", entry)
        self.assertEqual(entry.count("Callback for this stage"), 1)
        self.assertIn(nav.HALT_LINE, entry)
        # test starts no Improve child, and its packet says nothing about Improve (owner rule 2026-10-10: Improve is
        # mentioned only as a directive); how to report a stop is the outcome shapes' (the trailing Improve-line sentence
        # is gone, 2026-10-11 dedupe), and the stage prints no Improve line.
        self.assertNotIn("advances directly", entry)
        self.assertNotIn("If work cannot continue, submit outcome 'blocked'", entry)
        self.assertFalse([line for line in entry.splitlines() if line.startswith("Improve:")])
        # A blocked result says what only a person or an outside service can unblock, as `awaiting` of one of three kinds.  The
        # packet's shape line leads to them (its own text or the run reference's #blocked, which holds the long form).
        blocked_line = next(line for line in entry.splitlines() if line.startswith("blocked ("))
        self.assertTrue(blocked_line.startswith('blocked (only a person or an outside service can unblock it): {"outcome": "blocked"'),
                        blocked_line)
        self.assertIn('"awaiting"', blocked_line)
        long_form = reference.render(advance(self.state(), "test"), Path("/simulation-only/run"))
        for kind in ('{"kind": "answer", "question": ', '{"kind": "present", "steps": ', '{"kind": "service", "service": '):
            self.assertIn(kind, blocked_line + "\n" + long_form)
        self.assertIn('"no_default": "..."', long_form)  # why no recorded default would do, which ShipLoop requires of every wait
        self.assertIn('\nsend-back: {"outcome": "send-back", "summary": "<what in the step plan or test spec is wrong>"}', entry)
        self.assertNotIn("blocked_by", entry)
        # No route offers a pause for a context clear: the host cannot be cleared from a packet.
        for route in ("inline", "ask-agent"):
            with self.subTest(route=route):
                packet = self.render(advance(self.state(route), "test"))
                self.assertNotIn("context-boundary", packet)
                self.assertNotIn("Recovery command, then the printed Resume", packet)
        self.assertIn("Optional work_items replaces the whole queue", self.render(advance(self.state(), "plan")))
        self.assertIn("replaces the queue after this item",
                      self.render(advance(self.state(), "reflect-and-revise")))
        outer = self.render(advance(self.state(), "system-test-author"))
        self.assertIn("Allowed outcomes: done | blocked | add-work (product work is missing: corrective work_items", outer)
        self.assertIn('\nadd-work: {"outcome": "add-work", "summary": "<what the corrective items fix>", "work_items": [', outer)
        for packet in (entry, outer):
            self.assertNotIn("reconcile", packet.split("Allowed outcomes:", 1)[1].split("\n", 1)[0])
            self.assertNotRegex(packet, r"\b(?:revise|replan|repeat)\b.{0,3}(?::|\|)")  # no retired name in an outcome list or shape
            self.assertNotIn("blocked_by", packet)

    def test_fresh_contexts_find_the_skill_card_and_the_item_plan(self):
        state = advance(self.state(), "implement")
        packet = self.render(state)
        card = PACKAGE / "SKILL.md"
        # The skill card line left the run rules (2026-10-11 dedupe): reference.md#policies lists it, and the packet's
        # one pointer line names that file.
        self.assertNotIn("ShipLoop skill card: ", packet)
        self.assertIn("(#policies, #rules, #recovery)", packet)
        self.assertIn("- ShipLoop skill card: " + str(card) + "\n", reference.render(state, Path("/simulation-only/run")))
        self.assertTrue(card.is_file())
        step_plan = next(entry["action"] for entry in state["history"] if entry["stage"] == "step-plan")
        # A source that "Results this stage builds on" lists is not printed again as a test source (2026-10-11
        # dedupe): the step-plan result and plan section are listed there, by the action id in the result path.
        self.assertIn("- W1 step-plan result: RUN/results/" + step_plan + ".md", packet)
        self.assertNotIn("Current item step-plan source action", packet)
        # Right after step-plan it is already the test-decision source; do not print it twice.
        test_spec = self.render(advance(self.state(), "test-spec"))
        self.assertNotIn("Current item step-plan source", test_spec)
        # ... and, listed under "Results this stage builds on", it is not printed as a test-decision source either.
        self.assertNotIn("Current item test-decision source action:", test_spec)
        self.assertIn("- W1 step-plan result: RUN/results/", test_spec)
        self.assertNotIn("Current item step-plan source", self.render(advance(self.state(), "step-plan")))
        # The inline route's "Execute this packet in this conversation..." run-rule line is gone: the preamble says it.
        # The Repository knowledge index line and the pointer to reference.md are one run-rule line since the second
        # re-cut pass; the card line is still listed in reference.md#policies.
        self.assertNotIn("Execute this packet in this conversation, submit its current callback yourself", packet)
        self.assertIn("do this stage here and submit its callback\nyourself; never clear or hand it off", packet)
        delegated = self.render(dict(state, delegation="ask-agent"))
        self.assertIn("Give the executing agent only the current action packet", delegated)
        self.assertIn("- W1 step-plan result: RUN/results/" + step_plan + ".md", delegated)
        self.assertNotIn("Current item step-plan source action", delegated)

    def test_the_item_review_checks_steps_built_apart_and_no_route_tells_the_model_to_commit(self):
        """Verify's assembly duty (integrate folded into it, 2026-10-10) moved to the review when verify retired (design T
        §9.1 2b-4c): the ask-agent route's one action builds every step, so its item review, worded for the steps, checks
        steps that conflict or disagree at an interface; one inline step has nothing of its own to assemble.  ShipLoop
        commits the change, so no route's document duty tells the model to assemble or commit."""
        assembly = "two steps that conflict, or disagree at an interface they share"
        steps = nav.guidance.for_steps(nav.guidance.IMPLEMENT_STEP_REVIEW_FOCUS, "S1 to S3", "src/**")
        self.assertIn(assembly, " ".join(steps.split()))
        self.assertNotIn(assembly, " ".join(nav.guidance.IMPLEMENT_STEP_REVIEW_FOCUS.split()))
        for route in ("inline", "ask-agent"):
            with self.subTest(route=route):
                text = " ".join(nav.guidance.prompt("document", delegation=route).split())
                self.assertNotIn("assemble or commit", text)
                self.assertIn("**Commit nothing yourself.**", text)
                self.assertIn("A system, release or real-boundary check the criteria need is an open item due at the "
                              "stage that makes it", text)

    def test_final_result_must_list_the_reviewed_queue(self):
        receipt = {"summary": "Synthetic receipt; no review claim."}
        queue = [{"id": "W1", "title": "Reviewed item"}, {"id": "W2", "title": "Second item"}]
        for stage, proposal in (("plan", queue), ("reflect-and-revise", [])):
            with self.subTest(stage=stage):
                state = advance(self.state(), stage)
                action = nav.current_action(state)["id"]
                waiting = nav.apply(state, action, {"outcome": "done", "summary": "Proposed.",
                                                    "work_items": proposal})
                # The Improve detail is in the handoff file ShipLoop writes (re-cut 2026-10-11), not the packet.
                self.assertIn("A done final_result must list the complete intended queue",
                              " ".join(nav.improve_handoff_text(None, self.run, waiting).split()))
                self.assertNotIn("complete intended queue", self.render(waiting))
                with self.assertRaisesRegex(nav.NavigatorError, "must list the complete intended queue"):
                    nav.finish_improve(waiting, action, receipt, {"outcome": "done", "summary": "Revised."})
                # Non-done dispositions and an explicit queue are unaffected.  Blocked is the one non-done outcome these
                # stages have (repeat is retired), and it names what it awaits.
                self.assertEqual(nav.stage_spec.stage(stage).outcomes, ("done", "blocked"))
                other = {"outcome": "blocked", "summary": "Waiting on a service.",
                         "awaiting": {"kind": "service", "service": "the registry", "check": "true",
                                      "no_default": "No recorded default makes the registry answer."}}
                nav.finish_improve(waiting, action, receipt, other)
                nav.finish_improve(waiting, action, receipt,
                                   {"outcome": "done", "summary": "Revised.", "work_items": proposal})

    def test_bound_improve_packets_carry_only_their_route(self):
        # The Improve packet is two instructions (re-cut 2026-10-11); the route text lives in the handoff file.
        with tempfile.TemporaryDirectory(prefix="shiploop-bound-walk-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            inline = bound_walk(repo, "inline", handoffs=True)
            delegated = bound_walk(repo, "ask-agent", handoffs=True)
        # 33 before test-spec lost its review, 32 before verify retired (design T §9.1 2b-4c)
        self.assertEqual(len([entry for entry in inline if entry[1] != "handoff"]), 31)
        for stage, kind, packet in inline:
            for text in BOUND_DELEGATED_TEXT:
                self.assertNotIn(text, packet, (stage, kind, text))
            if kind == "improve":
                self.assertNotIn("Delegation:", packet)
            if kind == "handoff":
                # The route text itself moved to the route file (plan U18); the handoff names its route.
                self.assertIn(" · Route: inline", packet)
                self.assertNotIn(" · Route: ask-agent", packet)
        route = route_text()    # the invariant Improve text that left the handoff (plan U18)
        self.assertIn("Delegation: inline. Run the selected Improve card", route)
        self.assertIn("start no reviewer, test-runner or executor agent unless the user asked for "
                      "independent review", route)
        for _stage, kind, packet in delegated:
            if kind == "handoff":
                self.assertIn(" · Route: ask-agent", packet)
        # Positive control: every phrase is live on the delegated route (its handoffs and the route file they name), so
        # the inline sweep above cannot pass merely because the wording changed.
        delegated_text = "\n".join(packet for _stage, _kind, packet in delegated) + "\n" + route
        for text in BOUND_DELEGATED_TEXT:
            self.assertIn(" ".join(text.split()), " ".join(delegated_text.split()), text)

    def test_a_bound_improve_handoff_prints_the_commit_command_early(self):
        # The command and the exact commit-message path sat at about 30 KB of a 47 KB packet, below improve-start: one
        # review wrote the wrong file name and was refused, another searched for the command (packet review
        # 2026-10-10, P-improve-1).  Now both the commit command and the callback sit inside the first 4,500 characters of
        # the handoff (plan U18), with the review focus ahead of them.  The planning packet prints no command: it names
        # parent-return.md, which improve-start writes with the command and its message rules.  Since 8f3d4cbe
        # improve-commit refuses a message with no Key learnings line, so the line shows that format and ends with it.
        with tempfile.TemporaryDirectory(prefix="shiploop-commit-walk-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            walks = {route: bound_walk(repo, route, handoffs=True) for route in ("inline", "ask-agent")}
        checked = planned = stepped = 0
        for route, packets in walks.items():
            for stage, kind, packet in packets:
                # The commit rules moved from the Improve packet into the handoff file (re-cut 2026-10-11).
                if kind != "handoff":
                    continue
                lines = packet.splitlines()
                with self.subTest(route=route, stage=stage):
                    commits = [i for i, line in enumerate(lines) if " improve-commit --run-dir=" in line]
                    first_section = next(i for i, line in enumerate(lines) if line == "## What the reviewed stage worked from")
                    early = packet[:packet.index("\n".join(lines[first_section:first_section + 1]))]
                    if stage == "plan":
                        self.assertEqual(commits, [])
                        pointer = next(line for line in lines if line.startswith("To commit a review iteration's changes"))
                        self.assertRegex(pointer, r"^To commit a review iteration's changes, run the improve-commit "
                                                  r"command in \S+/parent-return\.md; its message rules are there\.")
                        self.assertIn("Do not run git commit yourself.", pointer)
                        self.assertIn(pointer, early)
                        planned += 1
                        continue
                    if stage == "document":
                        # A step's review commits nothing (design T §8, 2b-4): its line says so, early, in place of the
                        # command, and the step's commit stage commits its edits.
                        self.assertEqual(commits, [])
                        self.assertIn(nav.STEP_REVIEW_COMMIT_LINE, early)
                        stepped += 1
                        continue
                    self.assertEqual(len(commits), 1, commits)
                    commit = lines[commits[0]]
                    self.assertTrue(commit.startswith("To commit a review iteration's changes"), commit)
                    written = re.search(r"write the commit message to (\S+) with a file-writing tool", commit).group(1)
                    self.assertEqual(written, "CHILD/commit-message.md")
                    self.assertIn("`Key learnings: none`", commit)
                    self.assertIn("column 1", commit)
                    command = commit.rsplit("Then run: ", 1)[1]
                    self.assertEqual(command.split()[2], "improve-commit")
                    child_dir = re.search(r"^CHILD = (\S+)", packet, re.M).group(1)
                    self.assertTrue(command.endswith("--message=" + child_dir + "/commit-message.md"), command)  # one file
                    # improve-commit names the Improve stage's id: the one the complete callback in this file names.
                    complete = next(line for line in lines if " shiploop complete --run-dir=" in line)
                    complete = complete[complete.index("python3 shiploop complete"):]
                    self.assertEqual(shlex.split(command)[4], shlex.split(complete)[4])
                    self.assertTrue(shlex.split(command)[4].startswith("--action="), command)
                    self.assertIn(commit, early)
                    checked += 1
        self.assertGreaterEqual(checked, 10)
        self.assertEqual(planned, 2)
        self.assertEqual(stepped, 2)

    def test_a_child_shiploop_could_not_start_leads_with_the_restart_command(self):
        """A start the runtime refused leaves the Improve stage pending: its packet's first instruction is the one
        restart route (improve-start --restart-stopped, with the Improve stage's id), then the usual two lines."""
        with tempfile.TemporaryDirectory(prefix="shiploop-restart-walk-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            packets = [(stage, text) for stage, kind, text in bound_walk(repo, "inline", started=False)
                       if kind == "improve"]
        self.assertTrue(packets)
        for stage, packet in packets:
            with self.subTest(stage=stage):
                lines = packet.splitlines()
                self.assertTrue(lines[0].startswith("ShipLoop navigator | improve | revision "), lines[0])
                restart_label = "ShipLoop could not start this review; start it again first: "
                view = assert_top_block(self, lines, callback_labels=(restart_label,), label=stage)
                restart = view["callback"]
                # The restart command is the first instruction, ahead of the usual two.
                self.assertLess(view.index("callback"), view.find("1. Run the improve skill on the ")[0])
                argv = shlex.split(restart.split("first: ", 1)[1])
                self.assertEqual(argv[2], "improve-start")
                self.assertEqual(argv[-1], "--restart-stopped")
                self.assertFalse(any(arg.startswith("--opening") for arg in argv), argv)
                complete = next(line for line in lines if line.startswith("2. When the improve skill"))
                self.assertEqual(shlex.split(complete.split("run: ", 1)[1])[4], argv[4])  # one id for both commands

    def test_no_improve_packet_may_perform_a_release_effect(self):
        # SPEC S-3 and environment-lifecycle.md#release-operation-ownership: a stage-scoped Improve assesses and records
        # its handoff, and no Improve child runs at release itself.  The release-plan Improve packet said "Improve may
        # perform deployments" in the packet that says it plans without executing release (packet review 2026-10-10,
        # P-imp-1).
        with tempfile.TemporaryDirectory(prefix="shiploop-release-guard-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            packets = bound_walk(repo, "inline", handoffs=True)
        # The Improve detail is in the handoff file, not the two-instruction packet (re-cut 2026-10-11).
        improve = {stage: " ".join(packet.split()) for stage, kind, packet in packets if kind == "handoff"}
        self.assertNotIn("release", improve)  # the walk binds no Improve child at the release stage
        for stage, packet in improve.items():
            self.assertNotIn("may perform deployments", packet, stage)
        text = improve["release-plan"]
        self.assertIn("does not execute or replay a release effect", text)
        self.assertIn("without executing release", text)

    def test_every_active_packet_leads_with_its_legal_callback_and_schedule_text(self):
        with tempfile.TemporaryDirectory(prefix="shiploop-callback-walk-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            walks = {route: bound_walk(repo, route, handoffs=True) for route in ("inline", "ask-agent")}
        planning = nav.guidance.PLANNING_REVIEW_STAGES
        for route, packets in walks.items():
            for stage, kind, packet in packets:
                with self.subTest(route=route, stage=stage, kind=kind):
                    # No packet-size bound: the owner prefers complete prompts (2026-09-25).
                    self.assertNotIn("Improve cadence", packet)
                    lines = packet.splitlines()
                    if kind == "handoff":
                        self.check_handoff(stage, planning, lines, packet)
                        continue
                    # An inline prefix may precede the header; nothing else may.
                    header = next(i for i, line in enumerate(lines)
                                  if line.startswith("ShipLoop navigator | "))
                    if kind == "improve":
                        # The bound Improve packet is two instructions (re-cut 2026-10-11): run the improve skill with
                        # the handoff path, then the Improve stage's complete.  Its header names the stage (owner,
                        # 2026-10-11: Improve is a stage of its own) and the reviewed result.
                        self.assertEqual(lines[header], "ShipLoop navigator | improve | revision "
                                         + lines[header].split("revision ", 1)[1].split(" |")[0]
                                         + " | the " + stage + " result")
                        self.assertEqual(header, 0)
                        view = assert_top_block(self, lines, label=route + " " + stage)
                        # D-26: the bound Improve packet carries neither the next pointer nor the owner rule
                        self.assertNotIn("pointer", view)
                        self.assertNotIn("owner", view)
                        first, _instruction = view.find("1. Run the improve skill on the " + stage + " result with this argument")
                        self.assertLess(view.index("header"), first)     # the two instructions follow the header ...
                        self.assertLess(first, view.index("callback"))   # ... and the callback is the second of them
                        argument = view.text_after(first)               # the improve skill's one argument line
                        self.assertTrue(argument.lstrip().startswith("ShipLoop Improve: "), argument)
                        self.assertTrue(argument.rstrip().endswith("/handoff.md"), argument)
                        callback = view["callback"]
                        self.assertTrue(callback.startswith("2. When the improve skill"), callback)
                        argv = shlex.split(callback.split("run: ", 1)[1])
                        self.assertEqual(argv[2], "complete")
                        # P12: no completion record; ShipLoop derives it from the review files.
                        self.assertFalse(any(arg.startswith("--result") for arg in argv), argv)
                        self.assertNotIn("improve-complete", packet)  # the verb is gone
                        self.assertNotIn("improve-start", packet)     # ShipLoop started the child
                        self.assertNotIn("improve-bind", packet)  # the card is bound at the transition
                        continue
                    self.assertRegex(lines[header],
                                     r"^ShipLoop navigator \| " + re.escape(stage) + r" \| revision \d+$")
                    lead = assert_top_block(self, lines, label=route + " " + stage)["callback"]
                    self.assertTrue(lead.startswith("Callback for this stage "), lead)
                    # The first callback line is the only one: "Call this when done:" is gone (2026-10-11 dedupe),
                    # so the lead carries the callback and the result file it reads.
                    self.assertNotIn("Call this when done:", packet)
                    command = shlex.split(lead.split("): ", 1)[1])
                    self.assertEqual(command[2], "complete")
                    self.assertFalse(any(arg.startswith("--result") for arg in command), command)
                    self.assertEqual(callback_result_path(lead).name, command[-1].split("=", 1)[1] + ".md")
                    # No producer packet mentions Improve ahead of time (owner rule 2026-10-10, re-cut 2026-10-11):
                    # no "Improve:" line, no "starts this action's Improve stage" sentence.
                    self.assertFalse([line for line in lines if line.startswith("Improve:")])
                    self.assertNotIn("starts this action's Improve stage", packet)
                    self.assertNotIn("single end-of-work Improve stage", packet)
                    self.assertNotIn("the Improve child's", packet)
                    if stage == "implement":
                        # An Improve child reviews every accepted step (owner decision 2026-10-10), so the
                        # packet must not say the result advances with no child.
                        self.assertNotIn("no Improve child runs for this stage", packet)
                    elif stage not in planning and stage != "reflect-and-revise":
                        # The blocked route is the outcome shapes' (the trailing sentence is gone, 2026-10-11 dedupe).
                        self.assertNotIn("advances directly", packet)
                        self.assertNotIn("If work cannot continue, submit outcome 'blocked'", packet)
                        self.assertIn("blocked", next(line for line in lines if line.startswith("Allowed outcomes:")))

    def check_handoff(self, stage, planning, lines, packet):
        """The handoff file holds what the old Improve packet led with (re-cut 2026-10-11)."""
        self.assertTrue(lines[0].startswith("# ShipLoop Improve handoff: the " + stage + " result"), lines[0])
        # ShipLoop wrote the opening and started the child (owner, 2026-10-11): the hand-off says so, names the opening
        # it wrote, and never asks the model to write it or to run improve-start; then the Improve stage's complete.
        started = next(line for line in lines
                       if line.startswith("ShipLoop started this review when the Improve stage began"))
        self.assertRegex(started, r"it wrote the opening \S+/opening\.md from the run's state")
        self.assertRegex(
            "\n".join(lines[:12]),
            r"(?m)^(?:Continue the already-started review once \(run directly; do not parse CHILD/packet\.json\): |"
            r"Run the receipt CHILD/packet\.json's next_argv once)",
        )
        self.assertIn("Do not write the opening or start the runtime yourself", started)
        self.assertNotIn("--opening", packet)
        self.assertNotIn("improve-complete", packet)
        self.assertFalse([line for line in lines if " improve-start " in line and "--restart-stopped" not in line])
        # The one command to finish is in the first lines (plan U18): inline after the runtime returns complete, on
        # ask-agent for the parent only.
        parent = next(line for line in lines[:12] if line.startswith(("When the runtime returns complete", "Parent only, after")))
        argv = shlex.split(parent[parent.index("python3 shiploop"):])
        self.assertEqual(argv[2], "complete")
        self.assertFalse(any(arg.startswith("--result") for arg in argv), argv)
        reviewed = re.search(r"\((nav-[0-9a-f]+)\)", lines[0]).group(1)
        self.assertEqual(argv[4].startswith("--action=nav-"), True, argv)
        self.assertNotEqual(argv[4], "--action=" + reviewed)  # the Improve stage's id, not the reviewed action's
        self.assertTrue(any(line.startswith("Evidence: write each review pass to ") for line in lines))
        if stage == "reflect-and-revise":
            self.assertIn("End-of-work review: this is the run's single Improve", packet)
            self.assertNotIn("Planning review focus", packet)
        elif stage == "document":   # the step's review follows its document stage (design T §8)
            self.assertIn("Implementation step review focus.", packet)
            self.assertNotIn("Planning review focus", packet)
            self.assertNotIn("End-of-work review", packet)
        else:
            self.assertIn(stage, planning)
            self.assertIn("Planning review focus.", packet)
            self.assertNotIn("End-of-work review", packet)


class AggregateImplementWordingTests(unittest.TestCase):
    """The ask-agent route issues one implement action for every step of the plan (its chain runs them), so the Goal,
    the Done-when, the loop's exit conditions and the Improve review focus name those steps and their paths instead of
    "this step" (U11, rev 4 Step 0.2).  The inline route issues one action per step and keeps the per-step wording."""

    STEPS = [{"id": "S1", "task": "Make change one.", "paths": ["a.py"]},
             {"id": "S2", "task": "Make change two.", "paths": ["pkg/b.py"]}]

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="shiploop-aggregate-")
        self.addCleanup(self.temp.cleanup)
        self.run = Path(self.temp.name) / "run"
        self.run.mkdir()
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()

    def state(self, delegation="inline"):
        return nav.new_state(str(self.repo), "Synthetic delegation request.", delegation=delegation)

    def render(self, state):
        return nav.render(None, self.run, state)

    def at_implement(self, delegation, steps=None):
        state = self.state(delegation)
        while nav.current_stage(state) != "implement":
            stage, action = nav.current_stage(state), nav.current_action(state)["id"]
            result = {"outcome": "done", "summary": "Synthetic " + stage + " declaration."}
            if stage == "plan":
                result["work_items"] = [{"id": "W1", "title": "Synthetic item"}]
            if stage == "step-plan":
                result.update(steps=steps or self.STEPS, paths=["a.py", "pkg/b.py"])
            state = nav.apply(state, action, result)
            if state.get("active_improve") is not None:
                state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
        return state

    def handoff(self, state):
        """The step review's hand-off: the build, its test and its document accepted (design T §8), the review bound."""
        for summary in ("Synthetic implement declaration.", "Synthetic test declaration."):
            state = nav.apply(state, nav.current_action(state)["id"], {"outcome": "done", "summary": summary})
        self.assertEqual(nav.current_stage(state), "document")
        action = nav.current_action(state)["id"]
        state = nav.apply(state, action, {"outcome": "done", "summary": "Synthetic document declaration."})
        child = state["active_improve"]
        selected = standalone.resolve_skill(str(CARD))
        state["active_improve"] = standalone.binding(state, action, child["stage"], child["seed_result"], selected,
                                                     improve_action=child["improve_action"])
        receipt = standalone.receipt_path(state["active_improve"])
        receipt.parent.mkdir(parents=True, exist_ok=True)
        receipt.write_text("{}", encoding="utf-8")
        return nav.improve_handoff_text(None, self.run, state)

    def flat(self, text):
        return " ".join(text.split())

    def test_a_one_step_inline_handoff_keeps_the_per_step_wording_byte_for_byte(self):
        text = self.handoff(self.at_implement("inline", self.STEPS[:1]))
        self.assertIn(prompts.IMPLEMENT_STEP_REVIEW_FOCUS_HEAD.rstrip(), text)    # the focus, then the Code craft rubric
        self.assertIn(prompts.CODE_CRAFT.rstrip(), text)
        row = stage_spec.stage("document")   # the reviewed stage: the step's review follows its document (design T §8)
        self.assertIn("Goal: " + row.goal[0].upper() + row.goal[1:], text)
        for condition in row.done_when:
            self.assertIn("- " + condition + "\n", text)
        self.assertNotIn(" to S1", text)

    def test_an_inline_step_review_names_its_one_step(self):
        """Design T §8: the inline route reviews each step after its document stage, so its focus and goal name that one
        step, never every step of the item."""
        text = self.flat(self.handoff(self.at_implement("inline", list(self.STEPS))))
        self.assertIn("This result is one step of the item's step plan", text)
        self.assertIn("Step S1 (1 of 2), the only work for this packet", text)
        self.assertNotIn("S1 to S2", text)

    def test_an_ask_agent_step_review_names_its_one_step_as_the_inline_one_does(self):
        text = self.flat(self.handoff(self.at_implement("ask-agent", list(self.STEPS))))
        self.assertIn("This result is one step of the item's step plan", text)
        self.assertIn("Step S1 (1 of 2), the only work for this packet", text)
        self.assertNotIn("S1 to S2", text)
        self.assertIn(prompts.IMPLEMENT_STEP_REVIEW_FOCUS_HEAD.rstrip().split("\n")[0], text)

    def test_the_packet_goal_and_the_loop_contract_say_one_step_on_both_routes(self):
        for delegation in ("ask-agent", "inline"):
            with self.subTest(delegation=delegation):
                state = self.at_implement(delegation)
                action = nav.current_action(state)["id"]
                contract = loops.contract(self.run, state, action)
                # The first condition is the row's own, ending with the criteria assigned to the step (T11).
                self.assertTrue(contract["exit_condition"].splitlines()[0].startswith(
                    "1. " + stage_spec.stage("implement").done_when[0]))
                self.assertNotIn("S1 to S2", self.flat(self.render(state)))
                self.assertNotIn("for the change of every step", contract["work"])
                self.assertTrue(contract["work"].startswith("Implement all of step S1 of this item's plan"))


class DelegationCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="shiploop-delegation-cli-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.repo = self.base / "product"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)
        self.run = self.base / "run"
        self.env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull}

    def cli(self, *args):
        completed = subprocess.run([sys.executable, "-B", str(CLI), *map(str, args)], cwd=self.base,
                                   text=True, capture_output=True, timeout=60, env=self.env)
        if completed.stdout:
            completed.stdout = _with_packet_file(completed.stdout)
        return completed

    def init(self, *args):
        return self.cli("init", "--repo", self.repo, "--run-dir", self.run,
                        "--prompt", "Synthetic delegation CLI request.", *args)

    def saved(self):
        return store.read_record(self.run / "state.md")

    def test_new_runs_default_to_inline_and_accept_ask_agent(self):
        result = self.init()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.saved()["delegation"], "inline")
        other = self.base / "ask-run"
        result = self.cli("init", "--repo", self.repo, "--run-dir", other, "--prompt", "Other.",
                          "--delegation", "ask-agent")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(store.read_record(other / "state.md")["delegation"], "ask-agent")

    def test_removed_init_modes_are_rejected_before_creating_a_run(self):
        # The single home for rejecting removed init modes and the retired
        # protocol selector.
        for extra in (("--execution-mode", "navigator-v2"),
                      ("--execution-mode", "navigator-v1"), ("--execution-mode", "managed"),
                      ("--execution-mode", "legacy")):
            for delegation in ((), ("--delegation", "inline")):
                with self.subTest(extra=extra, delegation=delegation):
                    result = self.init(*delegation, *extra)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertIn("invalid choice", result.stderr)
                    self.assertFalse(self.run.exists())
        for version in ("2", "3", "4"):
            with self.subTest(navigator_version=version):
                result = self.init("--navigator-version", version)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("unrecognized arguments: --navigator-version", result.stderr)
                self.assertFalse(self.run.exists())

    def test_init_retry_cannot_change_delegation_and_toggle_is_explicit(self):
        self.assertEqual(self.init().returncode, 0)
        before = (self.run / "state.md").read_bytes()
        refused = self.init("--delegation", "ask-agent")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("differs from this run's recorded delegation inline; rerun without --delegation",
                      refused.stderr)
        self.assertEqual(before, (self.run / "state.md").read_bytes())
        self.assertEqual(self.init("--delegation", "inline").returncode, 0)
        self.assertEqual(before, (self.run / "state.md").read_bytes())

        switched = self.cli("delegation", "--run-dir", self.run, "--set", "ask-agent")
        self.assertEqual(switched.returncode, 0, switched.stderr)
        self.assertIn("ShipLoop navigator | intake |", switched.stdout)
        after = self.saved()
        self.assertEqual((after["delegation"], after["revision"]), ("ask-agent", 1))
        same = (self.run / "state.md").read_bytes()
        self.assertEqual(self.cli("delegation", "--run-dir", self.run, "--set", "ask-agent").returncode, 0)
        self.assertEqual(same, (self.run / "state.md").read_bytes())

    def test_toggle_requires_a_value_and_an_existing_v3_v4_run(self):
        self.run.mkdir()
        missing = self.cli("delegation", "--run-dir", self.run, "--set", "inline")
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("delegation needs an existing run", missing.stderr)
        self.assertFalse((self.run / "state.md").exists())
        self.assertNotEqual(self.cli("delegation", "--run-dir", self.run).returncode, 0)

    def test_toggle_during_a_bound_improve_child_applies_from_the_next_action(self):
        self.assertEqual(self.init("--improve-skill", CARD).returncode, 0)
        # intake, discovery and research are not planning stages and advance
        # directly with no Improve checkpoint; bind at the next stage, spec.
        for _ in range(3):
            action = self.saved()["action"]["id"]
            result_path = self.run / "inbox" / (action + ".md")
            advance = {"outcome": "done", "summary": "Synthetic advance (S1)."}
            if self.saved()["stage"] == "discovery":
                advance["needed_inputs"] = []   # a done discovery lists them (shiploop_needed_inputs)
            store.write_record(result_path, advance)
            self.assertEqual(self.cli("complete", "--run-dir", self.run, "--action", action,
                                      "--result", result_path).returncode, 0)
        self.assertEqual(self.saved()["stage"], "spec")
        action = self.saved()["action"]["id"]
        result_path = self.run / "inbox" / (action + ".md")
        # A done spec lists its primary requirements, each with an entry in the living spec (run-5 batch F6).
        (self.repo / "docs" / "shiploop").mkdir(parents=True, exist_ok=True)
        (self.repo / "docs" / "shiploop" / "spec.md").write_text("## Requirements\n\n- R-1: The request.\n",
                                                                 encoding="utf-8")
        store.write_record(result_path, {"outcome": "done", "summary": "Synthetic spec.", "primary": ["R-1"],
                                         "defaults": []})
        self.assertEqual(self.cli("complete", "--run-dir", self.run, "--action", action,
                                  "--result", result_path).returncode, 0)
        # ShipLoop bound the run's Improve card and started the review at the transition (owner, 2026-10-11): no
        # improve-bind, and the child's opening and receipt are already on disk.
        child = self.saved()["active_improve"]
        self.assertIsNotNone(child["skill"])
        self.assertTrue(standalone.receipt_path(child).is_file())
        self.assertTrue(standalone.receipt_path(child).with_name("opening.md").is_file())
        switched = self.cli("delegation", "--run-dir", self.run, "--set", "ask-agent")
        self.assertEqual(switched.returncode, 0, switched.stderr)
        # The bound child keeps its inline route; later actions use ask-agent.
        # The Improve packet is two instructions (re-cut 2026-10-11): the route text is in the handoff file it names,
        # and the "Delegation change" line (REPORTED) is no longer printed on Improve packets; the hold is on the state.
        self.assertIn("1. Run the improve skill on the spec result with this argument", switched.stdout)
        handoff = Path(re.search(r"(?m)^ {7}ShipLoop Improve: (\S+)", switched.stdout).group(1))
        self.assertIn(" · Route: inline", handoff.read_text(encoding="utf-8"))
        self.assertNotIn(" · Route: ask-agent", handoff.read_text(encoding="utf-8"))
        self.assertNotIn("Prefer a native fresh worker", switched.stdout + handoff.read_text(encoding="utf-8"))
        self.assertEqual(self.saved()["delegation_hold"], {"action": action, "route": "inline"})

    def test_workspace_start_passes_delegation_and_refuses_a_changed_retry(self):
        def git(*args):
            subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True,
                           env=self.env)
        git("init", "-q", "-b", "main")
        git("config", "user.name", "Delegation Fixture")
        git("config", "user.email", "delegation@example.invalid")
        (self.repo / "README.md").write_text("fixture\n", encoding="utf-8")
        git("add", "README.md")
        git("commit", "-qm", "baseline")
        root = self.base / "workspace"
        args = ("workspace", "start", "--repo", self.repo, "--workspace-root", root,
                "--prompt", "Synthetic workspace delegation.")
        started = self.cli(*args, "--delegation", "ask-agent")
        self.assertEqual(started.returncode, 0, started.stderr)
        self.assertEqual(store.read_record(root / "run/state.md")["delegation"], "ask-agent")
        retry = self.cli(*args, "--delegation", "inline")
        self.assertNotEqual(retry.returncode, 0)
        self.assertIn("differs from this run's recorded delegation ask-agent; rerun without --delegation",
                      retry.stderr)
        self.assertEqual(self.cli(*args).returncode, 0)
        default_root = self.base / "default-workspace"
        started = self.cli("workspace", "start", "--repo", self.repo, "--workspace-root", default_root,
                           "--prompt", "Default workspace delegation.")
        self.assertEqual(started.returncode, 0, started.stderr)
        self.assertEqual(store.read_record(default_root / "run/state.md")["delegation"], "inline")

    def test_graph_dry_run_defaults_to_new_run_delegation(self):
        default = self.cli("graph-dry-run", "--scenario", "delivery", "--format", "markdown")
        self.assertEqual(default.returncode, 0, default.stderr)
        # Inner packets open with "Delegation: inline: ..." (the two-line preamble, re-cut 2026-10-11).
        self.assertIn("Delegation: inline: do this stage here", default.stdout)
        delegated = self.cli("graph-dry-run", "--scenario", "delivery", "--format", "markdown",
                             "--delegation", "ask-agent")
        self.assertEqual(delegated.returncode, 0, delegated.stderr)
        self.assertIn("Prefer a native fresh worker", delegated.stdout)
        agents = self.cli("graph-dry-run", "--scenario", "delivery", "--format", "markdown",
                          "--delegation", "agents", "--host", "codex")
        self.assertEqual(agents.returncode, 0, agents.stderr)
        self.assertIn("Delegation: agents: run this producer stage inline", agents.stdout)
        self.assertIn("Optional read-only fan-out (`delegation: agents`)", agents.stdout)
        self.assertIn("Optional read-only failure diagnosis (`delegation: agents`)", agents.stdout)
        self.assertIn("Host hint (codex):", agents.stdout)


class AgentsHybridDelegationTests(unittest.TestCase):
    """Direct native-agents hybrid mode (--delegation agents): inline producers, F17 read-only fan-out,
    forked planning reviews / fresh code reviews via CHILD/worker-brief.md, emit-time host hints, and provenance."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="shiploop-agents-delegation-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.run = self.base / "run"
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("CLAUDE", "CODEX", "GROK", "CURSOR", "__CURSOR", "OPENCODE", "SHIPLOOP_"))}
        self.env.update(SHIPLOOP_KEEPALIVE="off", SHIPLOOP_PROGRESS="off", PYTHONDONTWRITEBYTECODE="1")

    def cli(self, *args, extra_env=None):
        env = dict(self.env, **(extra_env or {}))
        return subprocess.run([sys.executable, "-B", str(CLI), *(str(a) for a in args)],
                              capture_output=True, text=True, cwd=self.base, env=env, timeout=60)

    def test_hybrid_review_context_splits_planning_fork_and_code_fresh(self):
        for stage in ("spec", "test-strategy", "plan", "step-plan", "system-test-author", "release-plan"):
            self.assertEqual(nav.improve_review_context(stage), "fork", stage)
        for stage in ("document", "reflect-and-revise"):
            self.assertEqual(nav.improve_review_context(stage), "fresh", stage)

    def test_agents_producers_stay_inline_and_fanout_only_on_read_only_stages(self):
        state = nav.new_state(str(self.repo), "Agents delegation walk.", delegation="agents")
        run = self.base / "walk-run"
        run.mkdir()
        seen = {}
        while state["status"] == "active":
            stage = nav.current_stage(state)
            packet = nav.render(None, run, state, host="codex")
            seen[stage] = packet
            if stage in prompts.READ_ONLY_FANOUT_STAGES:
                self.assertIn("Optional read-only fan-out (`delegation: agents`)", packet, stage)
                self.assertNotIn("Optional read-only failure diagnosis (`delegation: agents`)", packet, stage)
                self.assertIn("127.0.0.1:0", packet, stage)
                self.assertIn("pkill -f", packet, stage)
                self.assertIn("non-terminal wake-up until the terminal result arrives", packet, stage)
                self.assertIn("synthesize/reconcile findings", packet, stage)
                self.assertIn("Host hint (codex):", packet, stage)
            elif stage in prompts.FAILURE_DIAGNOSIS_FORK_STAGES:
                self.assertIn("Optional read-only failure diagnosis (`delegation: agents`)", packet, stage)
                self.assertNotIn("Optional read-only fan-out (`delegation: agents`)", packet, stage)
                self.assertIn("(never Ask Agent)", packet, stage)
                self.assertIn("Inherit this session's model, effort, tools and permissions", packet, stage)
                self.assertIn("one observation wait of at least 120 s", packet, stage)
                self.assertIn("non-terminal wake-up until the terminal result arrives", packet, stage)
                self.assertIn("same handle", packet, stage)
                self.assertIn("path:line", packet, stage)
                self.assertIn("one check that could disprove it", packet, stage)
                self.assertIn("never read files alone", packet, stage)
                self.assertIn("apply any fix yourself", packet, stage)
                self.assertIn("If this host cannot inherit this conversation, investigate inline.", packet, stage)
                self.assertIn("Host hint (codex):", packet, stage)
            else:
                self.assertNotIn("Optional read-only fan-out (`delegation: agents`)", packet, stage)
                self.assertNotIn("Optional read-only failure diagnosis (`delegation: agents`)", packet, stage)
                self.assertNotIn("Host hint (codex):", packet, stage)
            for forbidden in DELEGATED_ROUTE_TEXT:
                self.assertNotIn(forbidden, packet, (stage, forbidden))
            res = {"outcome": "done", "summary": f"Synthetic {stage}."}
            if stage == "plan":
                res["work_items"] = [{"id": "W1", "title": "Item one"}]
            state = nav.apply(state, nav.current_action(state)["id"], res)
            if state.get("active_improve") is not None:
                state = nav.finish_improve(state, state["active_improve"]["action_id"], {"summary": "Synthetic."})
        self.assertIn("Delegation: agents: run this producer stage inline", seen["implement"])
        self.assertIn("Bind no chain and dispatch no writing worker.", seen["implement"])
        self.assertNotIn("Bind no chain and dispatch no worker.", seen["implement"])
        self.assertIn("Leave every existing line verbatim (never edit or remove a pending-verification line).",
                      seen["document"])
        self.assertIn("keep R-<n> entries declarative", seen["spec"])
        self.assertNotIn("and pending implementation and checks.", seen["spec"])

    def test_agents_improve_packets_and_worker_brief_follow_hybrid_contract(self):
        selected = standalone.resolve_skill(str(CARD))
        state = nav.new_state(str(self.repo), "Hybrid Improve walk.", delegation="agents")
        run = self.base / "imp-run"
        run.mkdir()
        improve_packets = {}
        improve_packets_codex = {}
        briefs = {}
        handoffs = {}
        while state["status"] == "active":
            stage = nav.current_stage(state)
            action = nav.current_action(state)["id"]
            res = {"outcome": "done", "summary": f"Synthetic {stage}."}
            if stage == "plan":
                res["work_items"] = [{"id": "W1", "title": "Item one"}]
            state = nav.apply(state, action, res)
            child = state.get("active_improve")
            if child is not None:
                state["active_improve"] = standalone.binding(state, action, child["stage"],
                                                             child["seed_result"], selected,
                                                             improve_action=child["improve_action"])
                receipt = standalone.receipt_path(state["active_improve"])
                receipt.parent.mkdir(parents=True, exist_ok=True)
                receipt.write_text("{}", encoding="utf-8")
                improve_packets[stage] = nav.render(None, run, state, host="claude")
                improve_packets_codex[stage] = nav.render(None, run, state, host="codex")
                briefs[stage] = nav.improve_worker_brief_text(None, run, state)
                handoffs[stage] = nav.improve_handoff_text(None, run, state)
                contract = nav.improve_start_contract(None, run, state, nav.improve_opening_text(None, run, state))
                resource_locs = [r["locator"] for r in contract["context"]["resources"]]
                self.assertTrue(any(loc.endswith("worker-brief.md") for loc in resource_locs), stage)
                self.assertFalse(any(loc.endswith("host-owner.md") for loc in resource_locs), stage)
                state["active_improve"] = child
                state = nav.finish_improve(state, action, {"summary": "Synthetic."})
        # Planning review (`spec`) requests a forked worker; code reviews (`document`, `reflect-and-revise`) request fresh.
        self.assertIn("Launch ONE forked coding-capable native subagent", improve_packets["spec"])
        self.assertIn("Launch ONE fresh coding-capable native subagent with STRICTLY NO inherited parent conversation history",
                      improve_packets["document"])
        self.assertIn("Launch ONE fresh coding-capable native subagent with STRICTLY NO inherited parent conversation history",
                      improve_packets["reflect-and-revise"])
        for stage, pkt in improve_packets.items():
            self.assertLess(len(pkt), 3_200, f"agents Improve packet too large at {stage}: {len(pkt)}")
            self.assertLess(len(improve_packets_codex[stage]), 3_200,
                            f"agents Improve packet (codex) too large at {stage}: {len(improve_packets_codex[stage])}")
            self.assertIn("worker-brief.md", pkt)
            self.assertIn("Host hint (claude):", pkt)
            self.assertIn("never from files alone", pkt)
            self.assertIn("review the returned findings/changes/checks", pkt)
            self.assertIn("one observation wait of at least 120 s", pkt)
            self.assertIn("non-terminal wake-up wait again on the same handle until the terminal result arrives", pkt)
            self.assertIn("same handle", pkt)
            self.assertIn("never launch a second concurrent writer", pkt)
            expected_mode = "fresh" if stage in ("document", "reflect-and-revise") else "fork"
            self.assertIn(f"--review-mode={expected_mode}", pkt)
            self.assertIn("--review-mode=inline-fallback", pkt)
            if expected_mode == "fork":
                self.assertIn("model, effort, tools and permissions", pkt)
                self.assertIn("replace `--review-mode=fork` with `--review-mode=fresh`", pkt)
            else:
                self.assertIn("model, effort, tools and permissions", pkt)
                self.assertNotIn("replace `--review-mode=fork` with `--review-mode=fresh`", pkt)
            self.assertNotIn("host-owner.md", pkt)
            self.assertNotIn("improve-agent", pkt)
            self.assertIn(" · Route: agents", handoffs[stage])
            self.assertIn("#direct-review-workers-delegation-agents", handoffs[stage])
            self.assertNotIn("Native owner record:", handoffs[stage])
            self.assertIn("Worker brief:", handoffs[stage])
        # Worker briefs enforce leaf anti-recursion, canonical realpath, and stage-accurate commit rules.
        canon_repo = os.path.realpath(str(self.repo))
        self.assertIn(canon_repo, briefs["spec"])
        self.assertIn("avoid re-reading unchanged files already in your context", briefs["spec"])
        self.assertNotIn("avoid re-reading unchanged files already in your context", briefs["document"])
        self.assertNotIn("avoid re-reading unchanged files already in your context", briefs["reflect-and-revise"])
        self.assertIn("FIRST (before running any `improve-pass` command)", briefs["spec"])
        self.assertIn("FIRST (before running any `improve-pass` command)", briefs["document"])
        self.assertIn("Classify a pass that edits product, test, or knowledge files as `non-trivial`", briefs["spec"])
        self.assertIn("Classify a pass that edits product, test, or knowledge files as `non-trivial`", briefs["document"])
        self.assertIn("Do NOT spawn subagents", briefs["spec"])
        self.assertIn("improve-commit", briefs["spec"])
        self.assertIn("commit NOTHING", briefs["document"])

    def test_host_binding_cli_and_delegation_switch_and_review_mode_guard(self):
        hb = self.cli("host-binding", extra_env={"CLAUDECODE": "1"})
        self.assertEqual(hb.returncode, 0, hb.stderr)
        data = json.loads(hb.stdout)
        self.assertEqual((data["schema"], data["host"]), ("skill-craft/host-bindings/v2", "claude"))

        hb_override = self.cli("host-binding", "--host", "codex")
        self.assertEqual(hb_override.returncode, 0, hb_override.stderr)
        self.assertEqual(json.loads(hb_override.stdout)["binding"]["capacity"]["workers"], 3)

        init = self.cli("init", "--repo", self.repo, "--run-dir", self.run, "--delegation", "agents",
                        "--prompt", "Agents CLI check.", "--in-place")
        self.assertEqual(init.returncode, 0, init.stderr)
        self.assertEqual(store.read_record(self.run / "state.md")["delegation"], "agents")

        switched = self.cli("delegation", "--run-dir", self.run, "--set", "inline")
        self.assertEqual(switched.returncode, 0, switched.stderr)
        self.assertEqual(store.read_record(self.run / "state.md")["delegation"], "inline")

        # --review-mode is rejected on a producer stage's complete.
        state = store.read_record(self.run / "state.md")
        action = nav.current_action(state)["id"]
        inbox = self.run / "inbox" / f"{action}.md"
        store.write_record(inbox, {"outcome": "done", "summary": "S1: check."})
        refused = self.cli("complete", "--run-dir", self.run, "--action", action,
                           "--result", inbox, "--review-mode", "fork")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("--review-mode is only for an Improve stage's complete", refused.stderr)

    def test_passes_text_records_review_mode_and_delegation(self):
        selected = standalone.resolve_skill(str(CARD))
        state = nav.new_state(str(self.repo), "Passes metadata check.", delegation="agents")
        run = self.base / "passes-run"
        run.mkdir()
        while nav.current_stage(state) != "spec":
            state = nav.apply(state, nav.current_action(state)["id"], {"outcome": "done", "summary": "Synthetic."})
        act = nav.current_action(state)["id"]
        state = nav.apply(state, act, {"outcome": "done", "summary": "Synthetic spec."})
        child = standalone.binding(state, act, "spec", state["active_improve"]["seed_result"], selected,
                                   improve_action=state["active_improve"]["improve_action"])
        state["active_improve"] = child
        text_default = nav._passes_text(run, state, child, None)
        self.assertIn("Review mode: fork (delegation: agents).", text_default)
        text_fallback = nav._passes_text(run, state, child, None, review_mode="inline-fallback")
        self.assertIn("Review mode: inline-fallback (delegation: agents).", text_fallback)

    def test_failure_diagnosis_fork_absent_on_inline_and_ask_agent(self):
        for route in ("inline", "ask-agent"):
            state = nav.new_state(str(self.repo), "Inline and ask-agent isolation.", delegation=route)
            run = self.base / f"route-{route}"
            run.mkdir()
            seen = {}
            while state["status"] == "active":
                stage = nav.current_stage(state)
                if stage in prompts.FAILURE_DIAGNOSIS_FORK_STAGES:
                    seen[stage] = nav.render(None, run, state, host="codex")
                res = {"outcome": "done", "summary": f"Synthetic {stage}."}
                if stage == "plan":
                    res["work_items"] = [{"id": "W1", "title": "Item one"}]
                state = nav.apply(state, nav.current_action(state)["id"], res)
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, state["active_improve"]["action_id"], {"summary": "Synthetic."})
            for stage in prompts.FAILURE_DIAGNOSIS_FORK_STAGES:
                self.assertNotIn("Optional read-only failure diagnosis", seen[stage], (route, stage))
                self.assertNotIn("Host hint (", seen[stage], (route, stage))
            if route == "inline":
                self.assertIn("Bind no chain and dispatch no worker.", seen["implement"])

    def test_agents_failure_diagnosis_and_improve_packets_across_all_hosts(self):
        selected = standalone.resolve_skill(str(CARD))
        hosts = {
            "codex": "Host hint (codex):",
            "claude": "Host hint (claude):",
            "antigravity": "Host hint (antigravity):",
            "unknown": "Host hint (unknown):",
        }
        state = nav.new_state(str(self.repo), "All-host agents check.", delegation="agents")
        run = self.base / "all-hosts-run"
        run.mkdir()
        captured_producers = {}
        captured_improves = {}
        while state["status"] == "active":
            stage = nav.current_stage(state)
            action = nav.current_action(state)["id"]
            if stage in prompts.FAILURE_DIAGNOSIS_FORK_STAGES:
                captured_producers[stage] = {h: nav.render(None, run, state, host=h) for h in hosts}
            res = {"outcome": "done", "summary": f"Synthetic {stage}."}
            if stage == "plan":
                res["work_items"] = [{"id": "W1", "title": "Item one"}]
            state = nav.apply(state, action, res)
            child = state.get("active_improve")
            if child is not None:
                if stage in ("spec", "document"):
                    state["active_improve"] = standalone.binding(state, action, child["stage"],
                                                                 child["seed_result"], selected,
                                                                 improve_action=child["improve_action"])
                    receipt = standalone.receipt_path(state["active_improve"])
                    receipt.parent.mkdir(parents=True, exist_ok=True)
                    receipt.write_text("{}", encoding="utf-8")
                    captured_improves[stage] = {h: nav.render(None, run, state, host=h) for h in hosts}
                    state["active_improve"] = child
                state = nav.finish_improve(state, action, {"summary": "Synthetic."})
        for stage in prompts.FAILURE_DIAGNOSIS_FORK_STAGES:
            for h, prefix in hosts.items():
                pkt = captured_producers[stage][h]
                self.assertIn(prefix, pkt, (stage, h))
                self.assertLess(len(pkt), 33_000, f"agents {stage} packet too large on {h}: {len(pkt)}")
                prose = " ".join(line for line in pkt.splitlines() if not line.startswith("  | "))
                sentences = [s.strip() for s in re.split(r"(?<=[.;:])\s+", " ".join(prose.split()))
                             if len(s.strip()) > 80]
                repeated = sorted({s for s in sentences if sentences.count(s) > 1})
                self.assertEqual(repeated, [], (stage, h))
        for stage in ("spec", "document"):
            for h, prefix in hosts.items():
                pkt = captured_improves[stage][h]
                self.assertIn(prefix, pkt, (stage, h))
                self.assertLess(len(pkt), 3_000, f"agents {stage} improve packet too large on {h}: {len(pkt)}")
                self.assertIn("model, effort, tools and permissions", pkt, (stage, h))


if __name__ == "__main__":
    unittest.main()
