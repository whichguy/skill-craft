#!/usr/bin/env python3
"""Packet ordering and complete emission, with explicit legacy compact-head checks.

An ordered list of blocks builds the packet file and the normal complete print. On a two-item run with multi-step plans,
this suite checks both routes through every stage of the graph (test/shiploop_head_plans.py):

- each normal print is exactly the complete packet followed by one HEAD_END marker; a missing marker exposes a cut tail,
  while host middle elision requires the separate file-recovery instruction;
- active producer prints preserve the P0 and P1 tokens for their action, checks, status, duties, rules, inputs and result;
- a simulated middle cut remains visible, and the packet-file recovery pointer does not depend on the closing marker;
- print order, the one progress block inside the status hook's window, and one Keepalive marker remain stable;
- the explicitly requested legacy compact-head helper still selects required blocks before optional blocks.
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/shiploop/scripts"))
sys.path.insert(0, str(ROOT / "test/shiploop_e2e"))
sys.path.insert(0, str(ROOT / "test"))
import packets  # noqa: E402
import shiploop_head_plans as plans  # noqa: E402
import shiploop_loops as loops  # noqa: E402
import shiploop_navigator as navigator  # noqa: E402
import shiploop_packet_view as packet_view  # noqa: E402
import shiploop_prompts as prompts  # noqa: E402
import shiploop_protocol as protocol  # noqa: E402
import shiploop_reference as run_reference  # noqa: E402
import shiploop_stage_spec as stage_spec  # noqa: E402
import shiploop_status_hook as hook  # noqa: E402
import shiploop_test_loop as test_loop  # noqa: E402
import shiploop_store as store  # noqa: E402

CLI_PATH_LENGTH = 96          # a plugin-cache install: <root>/skills/shiploop/scripts/shiploop
INSTALL_RUN_DIR = 83          # the run directory a normal install has
LIVE_RUN_DIR = 163            # the run directory of the live run the plan was measured on
HOST_CUT = 30_000             # lowest common stdout ceiling across Claude Code, Codex, and Antigravity
HALF_WINDOW = 15_000          # simulated half-window kept at either end when modeling a host middle cut above HOST_CUT


def middle_cut_view(text: str) -> str:
    """Simulated middle-eliding host view above ``HOST_CUT`` (first and last ``HALF_WINDOW`` characters)."""
    return text if len(text) <= HOST_CUT else text[:HALF_WINDOW] + text[-HALF_WINDOW:]


_RENDERS: dict = {}


def renders(delegation: str, run_dir_length: int, lint: str = "report") -> dict:
    """{key: row} of the two-item run at a stated install (cached: each walk costs a second)."""
    cache_key = (delegation, run_dir_length, lint)
    if cache_key not in _RENDERS:
        walk = lambda case, route, work, run_dir: plans.full_walk(case, route, work, run_dir, lint=lint)  # noqa: E731
        _RENDERS[cache_key] = packets.offline_renders(plans.CASE, delegation, run_dir_length=run_dir_length,
                                                      cli_path_length=CLI_PATH_LENGTH, walk=walk)
    return _RENDERS[cache_key]


def item_of(state) -> str | None:
    return state["work_items"][state["work_index"]]["id"] if navigator.current_stage(state) in stage_spec.INNER else None


def tokens(key: str, row: dict, delegation: str, seen: dict) -> tuple[list[str], list[str]]:
    """(P0 tokens, P1 tokens) an active producer's printed text must hold, written from the fixture and the stage table."""
    state = row["state"]
    stage = plans.stage_of(key)
    item = item_of(state)
    # The exit conditions are worded as the packet words them: an implement step's first one ends with its criteria
    # (``loops.worded_stage``).
    spec = loops.worded_stage(stage, navigator._implement_scope(state, stage))
    p0 = ["ShipLoop navigator | " + stage + " | revision ", prompts.RECOVERY_POINTER_PREFIX, prompts.PACKET_POINTER_PREFIX,
          "Callback for this stage (", " complete --run-dir=", "Goal: ", "Checked by: ", "Keepalive marker: SHIPLOOP-RUN run=",
          "Current stage guidance:", "RULES (", "Result template:", "Allowed outcomes: ", "Fill the template: ",
          navigator.HEAD_END]
    # One progress block (packet review F6, 2026-10-17): the narrative at a milestone, else the status line.
    if "=== ShipLoop narrative ===" in row["whole"]:
        p0 += ["=== ShipLoop narrative ===", "=== end ShipLoop narrative ==="]
    else:
        p0 += ["\nWhere: ", " · Next: "]
    p0 += [header[:48] for header in plans.duty_headers(stage, delegation)]
    if stage in loops.STAGES:
        if stage in loops.ARGUMENT_STAGES:
            p0 += ["Until Loop (no iteration limit", loops.ARGUMENT_BEGIN, loops.ARGUMENT_END, "\nWork: ",
                   "Exit when ALL of these hold:", "Repeat while ", "\nContract: ", "\nReceipt: ",
                   "until_loop_ephemeral.py start --receipt", "Result: write the result first",
                   *(f"\n{number}. {condition}\n" for number, condition in enumerate(spec.done_when, 1))]
        else:
            # Decision 20 (owner 2026-10-18): outside ARGUMENT_STAGES the packet prints no argument -- only the
            # no-argument follow line and the Contract/Receipt line; the loop's own packets state Work, Exit and
            # Repeat each time (pinned in shiploop-loops.test.py), so the numbered exit conditions are not required
            # tokens of this printed head any more.
            p0 += ["Until Loop (no iteration limit", loops.NO_ARGUMENT_FOLLOW, "Contract: ", " · Receipt: ",
                   "until_loop_ephemeral.py start --receipt", "Result: write the result first"]
    else:
        p0 += ["Done when"]
    p1: list[str] = []
    if item is not None:
        entry = next(work for work in state["work_items"] if work["id"] == item)
        p1 += [f"Work item: {item} ({state['work_items'].index(entry) + 1}/{len(state['work_items'])}) — {entry['title'][:60]}",
               "Work item context: " + entry["context"][:60]]
    plan = plans.PLAN if item == "W1" else plans.SECOND_PLAN
    if stage == "implement" and delegation == "inline":
        index = seen.get((item, "implement"), 0)
        step = plan["steps"][index]
        # The Step block (implement-step fix plan 3.1, unit W2-B): its loop line, task, Proof and skills; no path fence.
        p1 += [navigator.STEP_LOOP_LINE,
               f"Step {step['id']} ({index + 1} of {len(plan['steps'])}), the only work for this packet: "
               + step["task"], "  Proof (ShipLoop runs it from WORKTREE at done; it must exit 0): " + step["proof"],
               "  Skills (use each; the summary says whether you did): "
               + (", ".join(skill["name"] for skill in step["skills"]) or "none"),
               "Lint each implementation step (report-only): "]
    # A step before any recorded command is due runs none (design T §9.1 2d, the minimum regression and the due cases): its
    # test packet says so instead of printing the rules for commands, and its document has nothing to rerun.
    commands = test_loop.stage_commands(state, stage, item)[0] if stage in ("test", "document") else []
    if stage == "test":
        p1 += (["Pass: exit 0 and at least one test run", "Floor of each focused and regression command: the larger of",
                "Base run: before the candidate run"] if commands
               else ["No command to run: no recorded command is due at this step"])
        p1 += ["Lint this item's changes (report-only): "]
    if stage == "document":
        # Document's done reruns what its own edits could affect, out of the commands its step's test stage ran
        # (design T §8.2, 2b-4b; verify's rerun list moved here when verify retired, 2b-4c).
        p1 += ["Step plan paths: " + ", ".join(plan["paths"])]
        if commands:
            p1 += ["Test rerun: on done, ShipLoop reruns what your edits since this stage began could affect"]
    if stage == "validate-existing":
        p1 += ["ShipLoop ran each expectation's check", "E2 absent  the helper is not there yet", "DOES NOT MATCH, exit 1"]
    if stage == "reflect-and-revise":
        p1 += ["Full ordered work queue: ", "Omit work_items to retain the future queue.", "Read every pending item's full title/context"]
    if state["history"] and state["history"][-1]["action"] in state["improve_results"]:
        p1 += ["Last accepted Improve lessons (", plans.LESSONS, "Prior Improve evidence and lessons: "]
    return p0, p1


def producers(delegation: str, run_dir_length: int, lint: str = "report"):
    """(key, row, p0, p1) for every active producer packet of the run, in order."""
    seen: dict = {}
    for key, row in renders(delegation, run_dir_length, lint).items():
        state = row["state"]
        if not plans.is_producer(key, state):
            continue
        stage = plans.stage_of(key)
        item = item_of(state)
        p0, p1 = tokens(key, row, delegation, seen)
        yield key, row, p0, p1
        seen[(item, stage)] = seen.get((item, stage), 0) + 1


class PrintedPacketTests(unittest.TestCase):
    def test_every_print_ends_with_one_head_end_marker(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for key, row in renders(delegation, INSTALL_RUN_DIR).items():
                with self.subTest(route=delegation, packet=key):
                    self.assertTrue(row["printed"].endswith("\n" + navigator.HEAD_END + "\n"))
                    # The pointer sentence may mention the marker; the closing marker itself appears once as a line.
                    self.assertEqual(row["printed"].splitlines().count(navigator.HEAD_END), 1)

    def test_every_normal_print_is_the_packet_file_plus_one_end_marker(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for key, row in renders(delegation, INSTALL_RUN_DIR).items():
                with self.subTest(route=delegation, packet=key):
                    self.assertNotIn(navigator.HEAD_END, row["whole"].splitlines())
                    whole_with_end = row["whole"] + navigator.HEAD_END + "\n"
                    if row["state"].get("active_improve") is not None or len(whole_with_end.encode("utf-8")) <= navigator.ENVELOPE_LIMIT:
                        self.assertEqual(row["printed"], whole_with_end)
                        self.assertFalse(row["head"])
                    else:
                        self.assertTrue(row["head"])
                        self.assertLessEqual(len(row["printed"].encode("utf-8")), navigator.ENVELOPE_LIMIT)
                        if row["state"]["status"] == "active":
                            self.assertLessEqual(len(row["printed"].encode("utf-8")), 4_500)
                        self.assertIsNotNone(packet_view.head_packet_path(row["printed"]))

    def test_producer_prints_keep_every_required_token_at_the_normal_install(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for key, row, p0, p1 in producers(delegation, INSTALL_RUN_DIR):
                with self.subTest(route=delegation, packet=key):
                    for token in [token for token in p0 + p1 if token != navigator.HEAD_END]:
                        self.assertIn(token, row["whole"])
                    stage = plans.stage_of(key)
                    for token in (
                        "ShipLoop navigator | " + stage + " | revision ",
                        prompts.RECOVERY_POINTER_PREFIX,
                        prompts.PACKET_POINTER_PREFIX,
                        "Callback for this stage (",
                        " complete --run-dir=",
                        prompts.OWNER_RULE,
                        "Goal: ",
                        "Keepalive marker: SHIPLOOP-RUN run=",
                        navigator.HEAD_END,
                    ):
                        self.assertIn(token, row["printed"])
                    self.assertLessEqual(len(row["printed"].encode("utf-8")), navigator.ENVELOPE_LIMIT)

    def test_producer_prints_are_complete_at_both_install_lengths(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for length in (INSTALL_RUN_DIR, LIVE_RUN_DIR):
                for key, row, p0, p1 in producers(delegation, length):
                    with self.subTest(route=delegation, run_dir=length, packet=key):
                        for token in [token for token in p0 + p1 if token != navigator.HEAD_END]:
                            self.assertIn(token, row["whole"], token)
                        self.assertLessEqual(len(row["printed"].encode("utf-8")), navigator.ENVELOPE_LIMIT)
                        self.assertIsNotNone(packet_view.packet_file_named(row["printed"]))

    OTHER_KINDS = {  # packet kind -> (a state test, the tokens its print must hold)
        "improve": (lambda key, state: state.get("active_improve") is not None,
                    ("ShipLoop navigator | improve | revision ", "Keepalive marker: SHIPLOOP-RUN run=",
                     ("Next command (", "1. Run the improve skill on the"))),  # unbound card, or bound; no progress block
        "paused": (lambda key, state: state["status"] == "paused",
                   ("ShipLoop navigator | ", "Full packet: ", "Paused, unfinished: ", "Resume: python3 ", "Keepalive marker: SHIPLOOP-RUN run=",
                    "=== ShipLoop narrative ===")),
        "blocked": (lambda key, state: state["status"] == "blocked",
                    ("ShipLoop navigator | ", "Full packet: ", "Keepalive marker: SHIPLOOP-RUN run=",
                     ("=== ShipLoop narrative ===", "Where: "))),
        "halted": (lambda key, state: state["status"] == "halted",
                   ("ShipLoop navigator | ", "Full packet: ", "Halted, unfinished: ", "No callback is valid while halted.",
                    "Keepalive marker: SHIPLOOP-RUN run=", "=== ShipLoop narrative ===")),
        "done": (lambda key, state: state["status"] == "done",
                 ("ShipLoop navigator | ", "Full packet: ", "It's all complete.", "Report: ", "=== ShipLoop narrative ===")),
    }

    def test_improve_paused_blocked_halted_and_done_prints_are_complete_and_keep_required_text(self):
        for delegation in ("inline", "ask-agent"):
            for length in (INSTALL_RUN_DIR, LIVE_RUN_DIR):
                found = dict.fromkeys(self.OTHER_KINDS, 0)
                rendered = dict(renders(delegation, length))
                # Include synthetic large (> 8 KB) blocked and done states to exercise non-active _stdout_envelope.
                with tempfile.TemporaryDirectory() as extra_tmp:
                    run_root = Path(extra_tmp) / ("r-" + "x" * 100 if length == LIVE_RUN_DIR else "r")
                    repo_root = Path(extra_tmp) / "repo"
                    run_root.mkdir(parents=True)
                    repo_root.mkdir()
                    blk = navigator.new_state(str(repo_root), "Build it.", delegation=delegation)
                    blk = navigator.apply(blk, navigator.current_action(blk)["id"], {
                        "outcome": "blocked", "summary": "Need confirmation",
                        "awaiting": {"kind": "answer", "question": "Which port? " + ("detail " * 400),
                                     "no_default": "Ask user"},
                    })
                    blk_full = navigator.render(None, run_root, blk)
                    rendered["synthetic-blocked"] = {
                        "state": blk, "whole": blk_full,
                        "printed": navigator.printed_text(None, run_root, blk, navigator.packet_path(run_root, blk), blk_full),
                    }
                    # Force envelope compression check even if rendered < 8 KB
                    rendered["synthetic-blocked-env"] = {
                        "state": blk, "whole": blk_full,
                        "printed": navigator.printed_text(None, run_root, blk, navigator.packet_path(run_root, blk),
                                                          blk_full, measure=lambda _v: 10**9),
                    }
                for key, row in rendered.items():
                    for kind, (is_kind, wanted) in self.OTHER_KINDS.items():
                        if not is_kind(key, row["state"]):
                            continue
                        found[kind] += 1
                        with self.subTest(route=delegation, run_dir=length, kind=kind, packet=key):
                            text = row["printed"]
                            whole_with_end = row["whole"] + navigator.HEAD_END + "\n"
                            if key != "synthetic-blocked-env" and len(whole_with_end.encode("utf-8")) <= navigator.ENVELOPE_LIMIT:
                                self.assertEqual(text, whole_with_end)
                            else:
                                self.assertLessEqual(len(text.encode("utf-8")), navigator.ENVELOPE_LIMIT)
                            self.assertEqual(text.splitlines().count(navigator.HEAD_END), 1)
                            if kind in ("paused", "blocked", "halted", "done"):
                                path = packet_view.packet_file_named(text)
                                self.assertIsNotNone(path)
                                without_marker = text.replace("\n" + navigator.HEAD_END + "\n", "\n")
                                self.assertEqual(packet_view.packet_file_named(without_marker), path)
                            for token in wanted:
                                alternatives = token if isinstance(token, tuple) else (token,)
                                hit = next((one for one in alternatives if one in text), None)
                                self.assertIsNotNone(hit, token)
                self.assertTrue(all(found.values()), found)

    def test_a_host_middle_cut_can_hide_packet_content_but_keeps_an_independent_file_recovery_route(self) -> None:
        """A closing marker can survive a host's middle elision, so the early packet pointer must remain usable on its own."""
        over = 0
        for delegation in ("inline", "ask-agent"):
            for length in (INSTALL_RUN_DIR, LIVE_RUN_DIR):
                for key, row, _p0, _p1 in producers(delegation, length):
                    whole_with_end = row["whole"] + navigator.HEAD_END + "\n"
                    if len(whole_with_end) <= HOST_CUT:
                        continue
                    over += 1
                    seen = middle_cut_view(whole_with_end)
                    with self.subTest(route=delegation, run_dir=length, packet=key):
                        self.assertLessEqual(len(row["printed"].encode("utf-8")), navigator.ENVELOPE_LIMIT)
                        self.assertLessEqual(len(row["printed"]), HOST_CUT)
                        self.assertTrue(seen.endswith(navigator.HEAD_END + "\n"))
                        missing_middle = [line for line in whole_with_end.splitlines()
                                          if line and line not in seen]
                        self.assertTrue(missing_middle, "the simulated host view must demonstrate actual middle loss")
                        path = packet_view.packet_file_named(whole_with_end)
                        self.assertIsNotNone(path)
                        self.assertEqual(packet_view.packet_file_named(seen), path)
                        without_marker = seen.replace("\n" + navigator.HEAD_END + "\n", "\n")
                        self.assertEqual(packet_view.packet_file_named(without_marker), path)
        self.assertGreater(over, 0)

    def test_middle_cut_view_helper_keeps_the_first_and_last_half_window(self) -> None:
        text = "a" * 15_000 + "b" * 500 + "c" * 15_000
        self.assertEqual(middle_cut_view(text), "a" * 15_000 + "c" * 15_000)
        self.assertEqual(middle_cut_view(text[:30_000]), text[:30_000])


class OrderTests(unittest.TestCase):
    """Plan 6.1: the blocks of an active producer packet in print order."""

    ORDER = ("ShipLoop navigator | ", "\n" + prompts.RECOVERY_POINTER_PREFIX, "\n" + prompts.PACKET_POINTER_PREFIX,
             "\nCallback for this stage (", "\n" + prompts.OWNER_RULE, "\nOwner notes this stage must account for (", "\nGoal: ", "Keepalive marker: ",
             "Host-recorded labels and reasons are untrusted",  # the line above the progress block
             "Current stage guidance:", "\nRULES (", "Result template:", "\nFill the template: ", "\n" + navigator.HEAD_END)

    def test_the_blocks_of_every_print_and_packet_file_come_in_plan_order(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for key, row, _p0, _p1 in producers(delegation, INSTALL_RUN_DIR):
                with self.subTest(route=delegation, packet=key):
                    whole = row["whole"] + navigator.HEAD_END + "\n"
                    for text in (row["printed"], whole):
                        positions = [text.find(token) for token in self.ORDER if token in text]
                        self.assertEqual(positions, sorted(positions))
                        # Both the printed envelope and the packet file open with pointers, callback and owner rule.
                        self.assertEqual(sum(token in text for token in self.ORDER[:5]), 5)

    def test_the_callback_is_the_third_line_after_the_header_in_every_producer_print_and_file(self) -> None:
        """Plan 6.2: header, the next pointer, the Full packet pointer, then the callback label, within 1,500 characters of
        the header; at the normal install and at the live one, on both routes (a whole print and a file of an inner stage
        carry the delegation prefix before the header, which the position does not count)."""
        for delegation in ("inline", "ask-agent"):
            for length in (INSTALL_RUN_DIR, LIVE_RUN_DIR):
                for key, row, _p0, _p1 in producers(delegation, length):
                    for form in ("printed", "whole"):
                        with self.subTest(route=delegation, run_dir=length, packet=key, form=form):
                            packet_view.assert_callback_after_pointers(self, row[form])

    def test_the_commands_the_top_block_prints_are_commands_the_status_hook_reads_and_a_planted_pipe_is_not(self) -> None:
        """The callback label asks for the command exactly as printed, because the status display reads the command: the
        printed callback, the next command of the first pointer line and the pause command all return a verb from the
        real hook (the check form prints no packet, so it returns none), and the same commands behind a pipe return nothing."""
        for delegation in ("inline", "ask-agent"):
            for key, row, _p0, _p1 in producers(delegation, INSTALL_RUN_DIR):
                with self.subTest(route=delegation, packet=key):
                    text = row["whole"]
                    view = packet_view.top_block(text)
                    # The label names the result path (complete reads it by default) and the reason; the command follows it.
                    label_end = view["callback"].index("): python3 ") + len("): ")
                    self.assertEqual(view["callback"][:label_end],
                                     prompts.callback_label(packet_view.callback_result_path(text)))
                    callback = view["callback"][label_end:]
                    following = view["pointer"][len(prompts.RECOVERY_POINTER_PREFIX):-len(prompts.RECOVERY_POINTER_SUFFIX)]
                    pause = next(line for line in text.splitlines() if line.startswith("Pause without consuming the action: "))
                    pause = pause.split(": ", 1)[1].split(" (only when", 1)[0]
                    self.assertEqual(hook._verb(callback), ("complete", None))
                    self.assertIsNone(hook._verb(packet_view.check_command(callback)))
                    self.assertEqual(hook._verb(following), ("next", None))
                    self.assertEqual(hook._verb(pause), ("pause", None))
                    self.assertIsNone(hook._verb(callback + " | head -5"))
                    self.assertIsNone(hook._verb(following + " 2>&1 | tail -3"))
                    self.assertIsNone(hook._verb("R=" + str(Path(following.split("--run-dir=")[1])) + "; " + following))

    def test_the_loop_block_sits_between_the_goal_and_the_status_in_a_looped_stage(self) -> None:
        """An implement step is the one exception (implement-step fix plan D4, unit W2-B): its Step block takes that
        place and its packet file ends with the loop. Compact envelopes carry the Until Loop prerequisite cue."""
        for delegation in ("inline", "ask-agent"):
            for key, row, _p0, _p1 in producers(delegation, INSTALL_RUN_DIR):
                if plans.stage_of(key) not in loops.STAGES:
                    continue
                with self.subTest(route=delegation, packet=key):
                    if row["head"]:
                        self.assertIn("Until Loop required", row["printed"])
                    text = row["whole"]
                    if plans.stage_of(key) == "implement":
                        self.assertLess(text.index("\nChecked by: "), text.index("\n" + navigator.STEP_LOOP_LINE))
                        self.assertLess(text.index("\nStep S"), text.index("Keepalive marker: "))
                        tail = text.replace(navigator.HEAD_END + "\n", "").rstrip().split("\n\n")[-1]
                        self.assertTrue(tail.startswith(loops.BLOCK_HEADING), tail[:80])
                        continue
                    self.assertLess(text.index("\nChecked by: "), text.index("Until Loop (no iteration limit"))
                    if plans.stage_of(key) in loops.ARGUMENT_STAGES:
                        self.assertLess(text.index(loops.ARGUMENT_END), text.index("Keepalive marker: "))
                    else:
                        # Decision 20: outside ARGUMENT_STAGES no argument markers are printed; the block's closing
                        # anchor is the Contract/Receipt line instead.
                        self.assertLess(text.index(" · Receipt: "), text.index("Keepalive marker: "))
                    # the start command follows the argument: the layout the Until Loop unit changes (its position test
                    # tightens this to the first 14 lines after the header)
                    header = text.index("ShipLoop navigator | ")
                    start = text.index("until_loop_ephemeral.py start --receipt")
                    self.assertLessEqual(text.count("\n", header, start), 40)

    def test_the_progress_block_ends_inside_the_status_hooks_window(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for length in (INSTALL_RUN_DIR, LIVE_RUN_DIR):
                for key, row, _p0, _p1 in producers(delegation, length):
                    with self.subTest(route=delegation, run_dir=length, packet=key):
                        # the hook finds exactly one progress block in its window: the narrative or the status line
                        shown = hook.packet_progress(row["printed"])
                        self.assertIsNotNone(shown)
                        self.assertLess(row["printed"].index(shown) + len(shown), hook.WINDOW)
                        self.assertNotIn("=== ShipLoop status ===", row["whole"])

    def test_a_print_names_the_keepalive_marker_once_and_repeats_no_long_line(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for key, row, _p0, _p1 in producers(delegation, INSTALL_RUN_DIR):
                with self.subTest(route=delegation, packet=key):
                    for text in (row["printed"], row["whole"]):
                        self.assertEqual(text.count("Keepalive marker: SHIPLOOP-RUN"), 1)
                    long_lines = [line for line in row["printed"].splitlines() if len(line) >= 80
                                  and not line.startswith(("      ", "Contract: ", "Receipt: "))]
                    repeated = {line[:90] for line in long_lines if long_lines.count(line) > 1}
                    self.assertEqual(repeated, set())

    def test_the_hooks_read_complete_prints(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for key, row, _p0, _p1 in producers(delegation, INSTALL_RUN_DIR):
                with self.subTest(route=delegation, packet=key):
                    for text in (row["printed"], row["whole"]):
                        self.assertIsNotNone(hook.packet_progress(text))  # the narrative or the status line
                        self.assertTrue(text.startswith((hook.HEADER, *hook.PREFIXES)))


class TierTests(unittest.TestCase):
    """Which tier each block of an active producer packet has (plan 6.1): the order says where a block sits, the tier says
    whether a head that would pass the cut gives it up.  The budget tests above only see a tier when a head is tight, so
    this pins them."""

    P0 = {"header", "top", "goal", "loop", "status", "duties", "result"}
    LOOKUP = {"reference-symbols", "guides", "reference-files", "builds-on", "owner-notes-accounted", "backchain-route"}
    CHROME = {"progress-view", "pause"}
    FILE = {"delegation", "halt", "pass-log", "run-context", "last-accepted", "deltas", "lint-records", "unverified",
            "discovery-links"}

    def blocks(self, delegation: str, stage: str):
        row = next(row for key, row in renders(delegation, INSTALL_RUN_DIR).items()
                   if plans.stage_of(key) == stage and plans.is_producer(key, row["state"]))
        with tempfile.TemporaryDirectory(prefix="shiploop-head-order-") as temp:
            run_dir = Path(temp) / "run"
            run_dir.mkdir()
            return navigator._producer_blocks(None, run_dir, row["state"], None, path=run_dir / "packets" / "p.md")

    def test_every_block_is_in_the_tier_the_plan_gives_it(self) -> None:
        for delegation, stage in (("inline", "implement"), ("inline", "test"), ("inline", "document"), ("inline", "reflect-and-revise"),
                                  ("inline", "validate-existing"), ("ask-agent", "step-plan"), ("inline", "step-plan")):
            with self.subTest(route=delegation, stage=stage):
                tiers = {block.name: block.tier for block in self.blocks(delegation, stage)}
                for names, tier in ((self.P0, navigator.P0), (self.LOOKUP, navigator.LOOKUP),
                                    (self.CHROME, navigator.CHROME), (self.FILE, navigator.FILE_ONLY)):
                    for name in names & set(tiers):
                        self.assertEqual(tiers[name], tier, name)
                self.assertEqual(tiers.get("quoted", navigator.QUOTED), navigator.QUOTED)
                for name, tier in tiers.items():
                    if tier == navigator.P1:
                        self.assertIn(name, {"answered", "owner-notes", "work-item", "revisit", "concerns", "case-delta", "step", "commit-scope",
                                             "expectation-results", "queue-rule", "test-rules", "rerun", "observed", "test-evidence",
                                             "workspace-return", "delivery", "lint-commands", "improve-lessons"})
                # Test's and document's Step block names the step just built and the skills the step plan lists for the
                # stage (design T §8.2c, F9), and document's its spec mark: required, so P0 (design T §9.1 2b-3, 2b-5);
                # implement's Step block is its stage input, P1.
                required = {"step"} if stage in ("test", "document") else set()
                for name in required & set(tiers):
                    self.assertEqual(tiers[name], navigator.P0, name)
                self.assertEqual([name for name in tiers if name not in
                                  self.P0 | self.LOOKUP | self.CHROME | self.FILE | {"quoted"} | required
                                  and tiers[name] != navigator.P1], [])

    def test_the_blocks_are_in_print_order_required_first_then_lookups_chrome_quoted_and_the_rest(self) -> None:
        # the stage's own input (P1) sits between the duties and the result template, both required: one rank
        order = [(navigator.P0, navigator.P1), (navigator.LOOKUP,), (navigator.CHROME,), (navigator.QUOTED,)]
        for delegation in ("inline", "ask-agent"):
            tiers = [block.tier for block in self.blocks(delegation, "step-plan") if block.tier != navigator.FILE_ONLY]
            ranks = [next(i for i, group in enumerate(order) if tier in group) for tier in tiers]
            self.assertEqual(ranks, sorted(ranks))

    def test_the_backchain_route_paragraph_prints_after_the_template_with_a_stub_in_the_duty(self) -> None:
        paragraph = "Follow the packet's Backchain planning guide for this stage's scoped outcome"
        for stage in ("step-plan", "reflect-and-revise"):
            row = next(row for key, row in renders("ask-agent", INSTALL_RUN_DIR).items()
                       if plans.stage_of(key) == stage and plans.is_producer(key, row["state"]))
            with self.subTest(stage=stage):
                whole = row["whole"]
                self.assertIn(plans.prompts.BACKCHAIN_STUB, whole)
                self.assertEqual(whole.count(paragraph), 1)
                self.assertLess(whole.index("Result template:"), whole.index(paragraph))
                self.assertLess(whole.index(plans.prompts.BACKCHAIN_STUB), whole.index("Result template:"))
                self.assertNotIn(paragraph, whole[:whole.index("Result template:")])
        for stage in plans.stage_spec.STAGES:
            for delegation in ("inline", "ask-agent"):
                text, moved = plans.prompts.prompt_split(stage, delegation=delegation)
                full = plans.prompts.prompt(stage, delegation=delegation)
                self.assertEqual(text.replace(plans.prompts.BACKCHAIN_STUB, moved) if moved else text, full)
                self.assertEqual(plans.prompts.BACKCHAIN_STUB in text, bool(moved))


_NODE_RENDERS: dict = {}


def node_renders(delegation: str) -> dict:
    """{key: row} of the offline node-fix-bug walk (packets.py --offline) at the normal install (cached)."""
    if delegation not in _NODE_RENDERS:
        _NODE_RENDERS[delegation] = packets.offline_renders(plans.CASE, delegation, run_dir_length=INSTALL_RUN_DIR,
                                                            cli_path_length=CLI_PATH_LENGTH)
    return _NODE_RENDERS[delegation]


class CitationTests(unittest.TestCase):
    """Packet review F3 (A AX-2, B6-2, C-1, G29-2, G32-1): what a print's guidance cites resolves inside that print.

    A guide or policy the stage text names by label prints as ``<label>: <path>`` (the head's ``guides`` block), unless
    the text already prints that guide's path; a packet line the text cites ("the printed `backchain-check`", "the
    packet's \"Loop resources\" line", "quoted below", the Backchain stub's paragraph) is in the print; a GUIDES/ path has
    its symbol defined.  Checked on both fixtures (the offline node-fix-bug walk and this suite's two-item walk), both
    routes, the normal install.
    """

    PACKET_LINES = (  # (the phrase the stage text cites a packet line by, a token of that line)
        ("printed `backchain-check`", "Backchain graph check: python3 "),
        ("printed Backchain planning run directory", "Backchain planning run directory: "),
        ('"Loop resources" line', "Loop resources for a repair or send-back request, under "),
        ('printed "Selected Backchain and Until Loop resources" block',
         "Selected Backchain and Until Loop resources (resolved"),
        ('"Results this stage builds on"', navigator.BUILDS_ON_HEAD),
        ("quoted below", navigator.HANDOFF_HEAD),
        ("the `test_cases` hand-off", "\ntest_cases ("),
        ("changed paths below", navigator.CHANGED_SINCE_BASE),
        ("results are below", "ShipLoop ran each expectation's check"),
        ('"Consumer checks (release-verify)" line', "Consumer checks (release-verify)"),
        (prompts.BACKCHAIN_STUB, "Follow the packet's Backchain planning guide"),
    )
    @staticmethod
    def rows():
        """(fixture, route, key, row) of every active producer print of both fixtures."""
        for fixture, rendered in (("node", node_renders), ("two-item", lambda route: renders(route, INSTALL_RUN_DIR))):
            for route in ("inline", "ask-agent"):
                for key, row in rendered(route).items():
                    if plans.is_producer(key, row["state"]):
                        yield fixture, route, key, row

    @staticmethod
    def unresolved(row) -> list[str]:
        """What the print's stage text cites and the packet file does not hold."""
        state, whole = row["state"], row["whole"]
        stage = navigator.current_stage(state)
        text = " ".join(navigator._named_text(state, stage, navigator.delegation(state)).split())
        located = {label for label, ref in prompts.STAGE_REFERENCES.get(stage, ())
                   if "GUIDES/" + ref.split("#", 1)[0] in text}
        labels = ({label for label, _ in prompts.STAGE_REFERENCES.get(stage, ())}
                  | {label for label, _ in run_reference.POLICIES} | {"Backchain planning guide"})
        missing = [label for label in sorted(labels)
                   if label in text and label not in located and "\n" + label + ": " not in whole]
        missing += [token for phrase, token in CitationTests.PACKET_LINES if phrase in text and token not in whole]
        item = item_of(state)
        if "packet's Step block" in text and item and navigator.implement_progress(state, item)[1] \
                and "\nStep S" not in whole:
            missing.append("\nStep S")
        if "GUIDES/" in whole and "GUIDES = " not in whole:
            missing.append("GUIDES = ")
        return missing

    def test_every_label_a_print_cites_resolves_inside_the_print(self) -> None:
        for fixture, route, key, row in self.rows():
            with self.subTest(fixture=fixture, route=route, packet=key):
                self.assertEqual(self.unresolved(row), [])

    def test_the_complete_print_preserves_the_same_cited_material_as_its_packet_file(self) -> None:
        for fixture, route, key, row in self.rows():
            with self.subTest(fixture=fixture, route=route, packet=key):
                if row["head"]:
                    self.assertLessEqual(len(row["printed"].encode("utf-8")), navigator.ENVELOPE_LIMIT)
                else:
                    self.assertEqual(row["printed"], row["whole"] + navigator.HEAD_END + "\n")
                self.assertEqual(row["printed"].splitlines().count(navigator.HEAD_END), 1)

    def test_an_inline_implement_print_includes_its_steps_criteria_and_the_hand_off_names_them(self) -> None:
        """B6-2: the Step block prints criteria by value and the hand-off names them by ID, without duplicating the text."""
        seen = 0
        for key, row in renders("inline", INSTALL_RUN_DIR).items():
            state = row["state"]
            if plans.stage_of(key) != "implement" or not plans.is_producer(key, state):
                continue
            item = item_of(state)
            done, steps = navigator.implement_progress(state, item)
            plan = plans.PLAN if item == "W1" else plans.SECOND_PLAN
            wanted = [row_ for row_ in plan["criteria"] if row_["id"] in steps[done]["criteria"]]
            with self.subTest(packet=key):
                text = row["whole"]
                self.assertIn("\n  Serves (each criterion this step satisfies, in the step plan's words):", text)
                for criterion in wanted:
                    self.assertEqual(text.count(criterion["text"]), 1, criterion["id"])
                    self.assertLess(text.index("\nStep " + steps[done]["id"]), text.index(criterion["text"]))
                self.assertIn(navigator.HANDOFF_HEAD, text)
                self.assertIn("criteria (" + item + " step-plan): " + ", ".join(c["id"] for c in wanted)
                              + " (printed in the Step block above)", text)
                self.assertIn(navigator.HANDOFF_HEAD, row["whole"])
                seen += 1
        self.assertGreaterEqual(seen, 3)


class BlockBudgetTests(unittest.TestCase):
    """``_select_head`` on synthetic blocks: what a head keeps, in what order it gives things up."""

    def block(self, name: str, tier: str, size: int = 100):
        return navigator._Block(name, tier, ["x" * size])

    def test_legacy_head_helper_limits_and_other_command_limit_remain_independent(self) -> None:
        self.assertEqual(navigator.HEAD_LIMIT, HOST_CUT)
        self.assertEqual(navigator.PRINT_LIMIT, 30_000)
        self.assertEqual(protocol.OUTPUT_LIMIT, 30_000)

    def test_required_blocks_are_never_left_out_even_over_the_limit(self) -> None:
        blocks = [self.block("a", navigator.P0, 25_000), self.block("b", navigator.P1, 6_000),
                  self.block("c", navigator.P0), self.block("d", navigator.LOOKUP), self.block("e", navigator.CHROME)]
        self.assertEqual([block.name for block in navigator._select_head(blocks)], ["a", "b", "c"])

    def test_optional_blocks_are_kept_while_they_fit_and_nothing_after_the_first_that_does_not(self) -> None:
        blocks = [self.block("a", navigator.P0, 29_000), self.block("l1", navigator.LOOKUP, 400),
                  self.block("l2", navigator.LOOKUP, 900), self.block("c1", navigator.CHROME, 50)]
        self.assertEqual([block.name for block in navigator._select_head(blocks)], ["a", "l1"])

    def test_quoted_blocks_are_the_last_optional_tier_and_nothing_stands_for_them_when_they_do_not_fit(self) -> None:
        """The packet's second pointer line says the file holds the quoted knowledge files and hand-offs, so a head that drops
        them says nothing more (the stub line that did is gone: plan 6.2, "the Knowledge-files sentence (folded into line B)")."""
        small = [self.block("a", navigator.P0, 5_000), self.block("q", navigator.QUOTED, 5_000)]
        self.assertEqual([block.name for block in navigator._select_head(small)], ["a", "q"])
        large = [self.block("a", navigator.P0, 27_000), self.block("l", navigator.LOOKUP, 500),
                 self.block("q", navigator.QUOTED, 5_000)]
        self.assertEqual([block.name for block in navigator._select_head(large)], ["a", "l"])
        # a block before the quoted files that does not fit ends the head: the quoted files go with it
        crowded = [self.block("a", navigator.P0, 28_900), self.block("l", navigator.LOOKUP, 1_100),
                   self.block("q", navigator.QUOTED, 10)]
        self.assertEqual([block.name for block in navigator._select_head(crowded)], ["a"])

    def test_an_optional_block_is_kept_exactly_when_the_printed_head_then_fits_the_limit(self) -> None:
        for size in range(29_600, 29_990, 50):
            with self.subTest(required=size):
                blocks = [self.block("a", navigator.P0, size), self.block("q", navigator.QUOTED, 200)]
                printed_with_q = len(navigator._text_of(blocks, head=True)) + 1 + len(navigator.HEAD_END) + 1
                kept = [block.name for block in navigator._select_head(blocks)]
                self.assertEqual(kept, ["a", "q"] if printed_with_q <= navigator.HEAD_LIMIT else ["a"])

    def test_a_block_may_print_a_shorter_text_in_the_head(self) -> None:
        block = navigator._Block("w", navigator.P1, ["long " * 100], ["short"])
        self.assertEqual(navigator._text_of([block]), "long " * 100)
        self.assertEqual(navigator._text_of([block], head=True), "short")

    def test_the_length_a_head_is_judged_by_is_replaceable(self) -> None:
        blocks = [self.block("a", navigator.P0, 16_000), self.block("l", navigator.LOOKUP, 5_000)]
        self.assertEqual(len(navigator._select_head(blocks)), 2)
        self.assertEqual(len(navigator._select_head(blocks, measure=lambda text: 2 * len(text))), 1)


class PlanRecordTests(unittest.TestCase):
    """Step-plan duty 9 keeps its trigger words and the three conditional topics live in references/plan-record.md.

    Ladder rung 4 of the efficiency plan's print-order unit: the head could not hold the whole duty at the live install
    length, so the three topics a plan records only when the item touches them moved, word for word, to a reference.
    """

    GUIDE = ROOT / "skills/shiploop/references/plan-record.md"
    # What each moved bullet said (a phrase of it, checked verbatim): the obligation stays whole in the guide.
    MOVED = (
        "Reopen the namespace and data entries in KNOWLEDGE/architecture.md ## Structure and each touched environment's tree",
        "collision check (import or load test, deploy validation, or name search)",
        "migration (unneeded, earlier step, this step, deploy obligation), round-trip check",
        "Reason for a changed placement or schema (Namespace and placement guidance, Schema and storage guidance, State and data assessment)",
        "labelled a source-check fixture apart from the runtime control",
        "confirm an external oracle (golden file, fixture, snapshot) agrees with the task",
        "a Design basis paragraph or exact section links, rechecking the Interaction design guide's matching subsections",
        "copy no prior plan",
        "a human-facing UI takes the ambition the request states, and with none stated defaults to ambitious and highly interactive: direct manipulation, inline editing, live preview, keyboard paths, animated transitions",
        "give the reason for any scaled back",
        "the UI decisions this step owns (UI planning ownership guide); locators of sources and checks",
    )

    def test_the_guide_holds_every_moved_obligation_and_stays_under_its_size(self) -> None:
        text = " ".join(self.GUIDE.read_text().split())
        self.assertLessEqual(len(self.GUIDE.read_text()), 8_000)
        for phrase in self.MOVED:
            with self.subTest(phrase=phrase[:60]):
                self.assertIn(phrase, text)

    def test_the_duty_names_each_trigger_and_the_guide_in_both_routes(self) -> None:
        # The interaction topic prints in the duty again for an item that names interactions, UI or service state (the
        # catalog render, ``interactions=True``); an item that names none gets the pointer only (``interactions=False``).
        for delegation in ("inline", "ask-agent"):
            for interactions in (False, True):
                duty = " ".join(plans.prompts.prompt("step-plan", delegation=delegation,
                                                     interactions=interactions).split())
                with self.subTest(route=delegation, interactions=interactions):
                    for trigger in ("adds or moves code or stored data",
                                    "replays a pinned value (fixed dice, seed data)",
                                    "changes interactions, UI or service state", "GUIDES/plan-record.md",
                                    "opening only its matching section"):
                        self.assertIn(trigger, duty)
                    for gone in ("collision check", "source-check fixture", "round-trip check"):
                        self.assertNotIn(gone, duty)
                    self.assertEqual("Design basis paragraph" in duty, interactions)
                    self.assertIn("the Coding decision guide's selection", duty)  # unconditional: stays in the duty

    def test_the_interaction_cue_follows_the_request_and_the_item(self) -> None:
        """The navigator prints the interaction bullet when the request or the item names interactions, UI or held state."""
        self.assertFalse(prompts.names_interactions(plans.CASE["prompt"], plans.CASE["work_item"]["title"],
                                                    plans.CASE["work_item"]["context"]))
        self.assertFalse(prompts.names_interactions(plans.SECOND_ITEM["title"], plans.SECOND_ITEM["context"]))
        for text in ("Add an inline-editable list view", "Accept report-complete events", "keep the client state",
                     "recover the subscription cursor after reconnect", "a settings screen with a save button",
                     "Build a new website", "Build a dashboard", "Create a graphical app", "Create a web app",
                     "Build a new application", "Build a web application", "Create a web page", "Create a web site",
                     "Create a landing page", "Create a mobile application"):
            with self.subTest(text=text):
                self.assertTrue(prompts.names_interactions("Fix a parser.", text))
        for text in ("Add a CLI export flag", "Process files in a headless worker", "State the rule in the README"):
            with self.subTest(non_interaction=text):
                self.assertFalse(prompts.names_interactions(text))

    def test_no_style_graphical_requests_receive_the_default_before_step_planning(self) -> None:
        """The spec head supplies the conditional starting direction before a plan can choose an unrelated style."""
        walk = lambda case, route, work, run_dir: plans.full_walk(  # noqa: E731
            case, route, work, run_dir, lint="report")
        for request in ("Build a new website", "Build a dashboard", "Build a notes app",
                        "Build a web application for shared expenses"):
            case = dict(plans.CASE, prompt=request,
                        work_item={"id": "W1", "title": request, "context": "No existing product or visual style."})
            for route in ("inline", "ask-agent"):
                rows = packets.offline_renders(case, route, run_dir_length=LIVE_RUN_DIR,
                                               cli_path_length=CLI_PATH_LENGTH, walk=walk)
                for stage in ("spec", "step-plan"):
                    row = next(row for key, row in rows.items() if plans.stage_of(key) == stage)
                    with self.subTest(request=request, route=route, stage=stage):
                        self.assertTrue(row["head"])
                        self.assertLessEqual(len(row["printed"].encode("utf-8")), navigator.ENVELOPE_LIMIT)
                        text = " ".join(row["whole"].split())
                        if stage == "spec":
                            self.assertIn("For a new graphical UI", text)
                            self.assertIn("fill unspecified visual choices", text)
                            self.assertIn("light expressive starting point: the light Google Gemini look and feel", text)
                            self.assertIn("Explicit visual constraints, established product identity "
                                          "and platform conventions take precedence", text)
                            self.assertIn("UI visual-direction guide", text)
                            self.assertIn("Record the named visual reference and starting appearance here", text)
                            self.assertIn("starts light with a dark option unless that precedence", text)
                        else:
                            self.assertIn("first UI planning reads the UI visual-direction guide", text)
                            self.assertIn("For each step adding/changing visible UI, the criterion itself names spec UI requirements", text)
                            self.assertLess(text.index("For each step adding/changing visible UI"),
                                            text.index("4. **`steps`**"))

    def test_an_interaction_item_step_plan_print_keeps_its_selected_design_basis(self) -> None:
        """The selected UI planning enrichments remain in the complete packet at both measured run-directory lengths."""
        case = dict(plans.CASE, prompt="Add a list view people reorder by drag and drop, with keyboard paths and an undo "
                                       "button; keep the list state in the client.")
        case["work_item"] = {"id": "W1", "title": "List view with drag-and-drop reordering and keyboard paths",
                             "context": ("Reuse the existing list component; animate moves with a reduced-motion "
                                         "alternative; state owner: the client store. ") * 8}
        walk = lambda active_case, route, work, run_dir: plans.full_walk(  # noqa: E731
            active_case, route, work, run_dir, lint="report")
        for delegation in ("inline", "ask-agent"):
            for length in (INSTALL_RUN_DIR, LIVE_RUN_DIR):
                rows = packets.offline_renders(case, delegation, run_dir_length=length,
                                               cli_path_length=CLI_PATH_LENGTH, walk=walk)
                packet = next(row for key, row in rows.items() if plans.stage_of(key) == "step-plan")
                printed = packet["printed"]
                with self.subTest(route=delegation, run_dir=length):
                    self.assertTrue(packet["head"])
                    self.assertLessEqual(len(printed.encode("utf-8")), navigator.ENVELOPE_LIMIT)
                    flat = " ".join(packet["whole"].split())
                    for cue in ("a Design basis paragraph", "Give baseline and delta;", "planned recovery checks;",
                                "design guidance identity and version or digest (or named fallback)",
                                "first UI planning reads the UI visual-direction guide and records or reuses an AD-<n>",
                                "selected AD ID and exact KNOWLEDGE file/section",
                                "visual anchors and rendered checks at required widths/themes",
                                "functional or deferred checks do not substitute",
                                "Unconfirmable conditions stay open via the route above",
                                "GUIDES/plan-record.md"):
                        self.assertIn(cue, flat)

                plain_rows = packets.offline_renders(plans.CASE, delegation, run_dir_length=length,
                                                     cli_path_length=CLI_PATH_LENGTH, walk=walk)
                plain_packet = next(row for key, row in plain_rows.items() if plans.stage_of(key) == "step-plan")
                plain = plain_packet["printed"]
                with self.subTest(route=delegation, run_dir=length, non_ui=True):
                    self.assertTrue(plain_packet["head"])
                    self.assertLessEqual(len(plain.encode("utf-8")), navigator.ENVELOPE_LIMIT)
                    flat_plain = " ".join(plain_packet["whole"].split())
                    # A keyword miss must not remove the semantic criterion rule. It applies only to a UI-changing step.
                    self.assertIn("For each step adding/changing visible UI, the criterion itself names spec UI requirements", flat_plain)
                    self.assertNotIn("first UI planning reads the UI visual-direction guide", flat_plain)

    def test_the_guide_is_a_stage_reference_with_a_heading_for_its_locator(self) -> None:
        label, locator = next(row for row in plans.prompts.STAGE_REFERENCES["step-plan"] if row[0] == "Plan record guide")
        self.assertEqual(locator, "plan-record.md#topics-the-item-touches")
        self.assertIn("## Topics the item touches", self.GUIDE.read_text())

    def test_a_step_plan_print_carries_the_trigger_words_in_both_routes_at_both_lengths(self) -> None:
        for delegation in ("inline", "ask-agent"):
            for length in (INSTALL_RUN_DIR, LIVE_RUN_DIR):
                for key, row, _p0, _p1 in producers(delegation, length):
                    if plans.stage_of(key) != "step-plan":
                        continue
                    with self.subTest(route=delegation, run_dir=length, packet=key):
                        self.assertIn("GUIDES/plan-record.md", row["whole"])
                        self.assertIn("interactions, UI or service state", row["whole"])


class EmitTests(unittest.TestCase):
    """``emit`` prints what ``printed_text`` says, and the file is the render."""

    def test_emit_prints_the_printed_text_and_writes_the_render(self) -> None:
        state = navigator.new_state("/repo", "Do the thing.")
        with tempfile.TemporaryDirectory(prefix="shiploop-head-order-") as temp:
            run_dir = Path(temp) / "run"
            run_dir.mkdir()
            store.write_record(run_dir / "state.md", state)
            state = store.read_record(run_dir / "state.md")
            shown = io.StringIO()
            with contextlib.redirect_stdout(shown):
                text = navigator.emit(None, run_dir, state)
            path = navigator.packet_path(run_dir, state)
            self.assertEqual(path.read_text(), text)
            self.assertEqual(shown.getvalue(), navigator.printed_text(None, run_dir, state, path, text))
            self.assertTrue(shown.getvalue().endswith(navigator.HEAD_END + "\n"))
            self.assertNotIn(navigator.HEAD_END, text.splitlines())  # the file has no closing line; its line B only names it

    def test_packet_one_places_progress_view_inside_head_window_without_duplicating_chrome(self) -> None:
        import os
        import shiploop_progress_serve as progress_serve
        # SHIPLOOP_VIEWER_URL is taken only when its host is one of this machine's own names, so the address uses the
        # name the hub itself advertises here (the short host name, or 127.0.0.1 when there is none).
        host = progress_serve.display_host(progress_serve.DEFAULT_BIND_HOST)
        state = navigator.new_state("/repo", "Do the thing.")
        with tempfile.TemporaryDirectory(prefix="shiploop-head-order-") as temp:
            run_dir = Path(temp) / "run"
            run_dir.mkdir()
            store.write_record(run_dir / "state.md", state)
            state = store.read_record(run_dir / "state.md")
            old_env = os.environ.get("SHIPLOOP_VIEWER_URL")
            os.environ["SHIPLOOP_VIEWER_URL"] = f"http://{host}:41730"
            try:
                packet = navigator.render(None, run_dir, state)
            finally:
                if old_env is None:
                    os.environ.pop("SHIPLOOP_VIEWER_URL", None)
                else:
                    os.environ["SHIPLOOP_VIEWER_URL"] = old_env
            url = f"http://{host}:41730/runs/{state['run_id']}/"
            self.assertEqual(packet.count("Progress view:"), 1)
            self.assertIn(url, packet)
            pos = packet.index("Progress view:")
            self.assertLess(pos, 5_000, f"Packet 1 Progress view at offset {pos} must survive ~5 KB head truncation")
            # Simulate Antigravity's ~10,240-byte middle cut (5,000-byte head + 5,000-byte tail)
            antigravity_cut = packet[:5_000] + "\n...\n" + packet[-5_000:]
            self.assertIn(url, antigravity_cut)
            # Packet 2+ keeps progress-view in CHROME after lookups
            blocks = navigator._producer_blocks(None, run_dir, self._second_state(state), None, path=run_dir / "packets" / "p.md")
            tiers = {block.name: block.tier for block in blocks}
            self.assertEqual(tiers.get("progress-view"), navigator.CHROME)

    @staticmethod
    def _second_state(state: dict) -> dict:
        action = navigator.current_action(state)
        return navigator.apply(state, action["id"], {"outcome": "done", "summary": "Mapped intake."})


class PrimaryRequirementPacketTests(unittest.TestCase):
    """Review of plan F3: complete plan and reflect-and-revise prints preserve the spec's primary requirement line."""

    def render(self, route: str, ids: list[str]) -> dict:
        import shiploop_primary as primary
        real = primary.primary_ids
        primary.primary_ids = lambda state: list(ids)
        try:
            walk = lambda case, r, work, run_dir: plans.full_walk(case, r, work, run_dir, lint="report")  # noqa: E731
            rows = packets.offline_renders(plans.CASE, route, run_dir_length=INSTALL_RUN_DIR,
                                           cli_path_length=CLI_PATH_LENGTH, walk=walk)
        finally:
            primary.primary_ids = real
        return {plans.stage_of(key): row for key, row in rows.items()
                if plans.stage_of(key) in ("plan", "reflect-and-revise") and plans.is_producer(key, row["state"])}

    def test_the_plan_and_reflect_and_revise_prints_keep_one_six_and_thirty_primary_requirements(self) -> None:
        for route in ("inline", "ask-agent"):
            for count in (1, 6, 30):
                with self.subTest(route=route, primary=count):
                    ids = ["R-" + str(n) for n in range(1, count + 1)]
                    for stage, row in self.render(route, ids).items():
                        self.assertIn("Primary requirements (spec primary)", row["whole"], stage)
                        self.assertTrue(row["printed"].endswith(navigator.HEAD_END + "\n"), stage)


if __name__ == "__main__":
    unittest.main()
