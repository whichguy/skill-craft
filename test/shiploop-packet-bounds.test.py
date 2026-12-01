#!/usr/bin/env python3
"""Large-context recovery checks; synthetic results, no Improve execution."""

from __future__ import annotations

import ast
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/shiploop/scripts"
sys.path.insert(0, str(SCRIPTS))
import shiploop_fields as fields  # noqa: E402
import shiploop_navigator as navigator  # noqa: E402
import shiploop_standalone_improve as bridge  # noqa: E402
import shiploop_store as store  # noqa: E402


class PacketBoundsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="shiploop-packet-bounds-")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.run = self.repo / "run"
        self.run.mkdir()

    def state(self, prompt="Implement the requested behavior."):
        # Bounds were measured on the delegated route's longer packets.
        return navigator.new_state(str(self.repo), prompt,
                                   delegation="ask-agent")

    def complete(self, state, **extra):
        action = navigator.current_action(state)
        waiting = navigator.apply(state, action["id"], {
            "outcome": "done", "summary": "Synthetic packet fixture", **extra,
        })
        if waiting.get("active_improve") is None:
            return waiting
        return navigator.finish_improve(waiting, action["id"], {
            "summary": "Synthetic review; no semantic claim", "lessons": "Read relevant references.",
        })

    def cold_packet(self, state):
        path = self.run / "state.md"
        store.write_record(path, state)
        before = path.read_bytes()
        cold = store.read_record(path)
        packet = navigator.render(None, self.run, cold)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(cold, state)
        return packet

    def test_large_work_context_is_recoverable_without_copying_it_into_packet(self):
        state = self.state()
        long_context = "c" * 2_000_000 + "REQUIRED_CONTEXT_TAIL"
        long_title = "t" * 100_000 + "TITLE_TAIL"
        while navigator.current_stage(state) != "step-plan":
            extra = {}
            if navigator.current_stage(state) == "plan":
                extra["work_items"] = [{"id": "W1", "title": long_title, "context": long_context}]
            state = self.complete(state, **extra)
        packet = self.cold_packet(state)
        self.assertNotIn(long_context, packet)
        self.assertIn("Full value: RUN/state.md; field work_items[0].context", packet)  # RUN is defined by the References block
        self.assertIn("work_items[0].context", packet)
        self.assertIn("work_items[0].title", packet)
        self.assertIn("Read the complete required context before acting", packet)
        self.assertEqual(state["work_items"][0]["context"], long_context)
        self.assertIn(navigator.current_action(state)["id"], packet)

    def test_large_original_request_retains_full_scope_in_durable_field(self):
        request = "r" * 2_000_000 + "KEEP_THIS_USER_CONSTRAINT"
        state = self.state(request)
        packet = self.cold_packet(state)
        self.assertNotIn(request, packet)
        self.assertIn("Excerpt only. The whole request, its sentences numbered S1..Sn:", packet)  # RUN/request.md, which intake cites
        self.assertEqual(state["prompt"], request)

    def test_large_pending_result_uses_exact_seed_locator_and_same_callback(self):
        state = self.state()
        while navigator.current_stage(state) != "spec":
            state = self.complete(state)
        action = navigator.current_action(state)
        summary = "s" * 2_000_000 + "SEED_CONSTRAINT_TAIL"
        waiting = navigator.apply(state, action["id"], {"outcome": "done", "summary": summary})
        self.assertIsNotNone(waiting.get("active_improve"))
        packet = self.cold_packet(waiting)
        # Packet re-cut (2026-10-11): the Improve packet is two instructions; the seed result and its exact locator
        # are in the handoff file ShipLoop writes (navigator.improve_handoff_text).
        handoff = navigator.improve_handoff_text(None, self.run, waiting)
        self.assertIn("active_improve.seed_result", handoff)
        self.assertIn("Outcome: done", handoff)
        self.assertIn(action["id"], handoff)
        self.assertNotIn(summary, handoff)
        self.assertNotIn(summary, packet)
        # The Improve stage has its own action id (2026-10-11): the packet's callback names it, not the producer's.
        self.assertIn(navigator.improve_id(waiting), packet)
        self.assertNotIn(action["id"], packet)
        self.assertNotIn("active_improve.seed_result", packet)
        self.assertEqual(waiting["active_improve"]["seed_result"]["summary"], summary)

    def test_many_long_evidence_references_keep_full_record_and_bound_packet(self):
        refs = [f"evidence/{index}/" + "x" * 1000 for index in range(1000)]
        state = self.complete(self.state(), evidence_refs=refs)
        action = state["history"][-1]["action"]
        packet = self.cold_packet(state)
        self.assertIn(f"accepted.{action}.evidence_refs", packet)
        self.assertEqual(state["accepted"][action]["evidence_refs"], refs)

    def test_short_context_and_request_still_render_in_full(self):
        state = self.state("Keep the exact short user request.")
        packet = self.cold_packet(state)
        self.assertIn(state["prompt"], packet)
        self.assertNotIn("Read the complete required context before acting", packet)

    def test_large_block_reason_keeps_resume_route(self):
        state = navigator.control(self.state(), "pause", reason="b" * 2_000_000 + "REASON_TAIL")
        packet = self.cold_packet(state)
        self.assertIn("status_reason", packet)
        self.assertIn("Resume:", packet)

    def test_large_active_and_nonactive_packets_print_compact_envelope_and_full_override(self):
        """Past ENVELOPE_LIMIT, normal stdout prints a compact envelope pointing at the full packet file; full=True and
        SHIPLOOP_PACKET_STDOUT=full still print the whole body regardless of size or run status."""
        import contextlib, io, os
        from unittest import mock
        active = self.state()
        paused = navigator.control(active, "pause", reason="user asked")
        real_active = navigator.render(None, self.run, active) + "\n" + "x" * 100_000 + "\nACTIVE_SUFFIX\n"
        real_paused = navigator.render(None, self.run, paused) + "\n" + "y" * 100_000 + "\nPAUSED_SUFFIX\n"
        for state, text in ((active, real_active), (paused, real_paused)):
            store.write_record(self.run / "state.md", state)
            path = navigator.packet_path(self.run, state)
            with self.subTest(status=state["status"], mode="compact"), mock.patch.object(
                navigator, "render_with_fields", return_value=(text, {})
            ):
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    navigator.emit(None, self.run, state)
                out = printed.getvalue()
                self.assertLessEqual(len(out.encode("utf-8")), navigator.ENVELOPE_LIMIT)
                self.assertIn(f"Full packet: {path} - ", out)
                if state["status"] == "paused":
                    self.assertIn(f"open {path} if you need the full run context", out)
                    self.assertIn("Resume:", out)
                    self.assertIn("user asked", out)
                else:
                    self.assertIn("Open and read ALL ", out)
                self.assertEqual(out.splitlines().count(navigator.HEAD_END), 1)
                self.assertEqual(path.read_text(), text)

            for full_mode in ("arg", "env"):
                with self.subTest(status=state["status"], mode=full_mode), mock.patch.object(
                    navigator, "render_with_fields", return_value=(text, {})
                ):
                    printed = io.StringIO()
                    env_ctx = (
                        mock.patch.dict(os.environ, {"SHIPLOOP_PACKET_STDOUT": "full"})
                        if full_mode == "env"
                        else contextlib.nullcontext()
                    )
                    with env_ctx, contextlib.redirect_stdout(printed):
                        navigator.emit(None, self.run, state, full=(full_mode == "arg"))
                    expected = text + navigator.HEAD_END + "\n"
                    self.assertGreater(len(printed.getvalue()), 100_000)
                    self.assertEqual(printed.getvalue(), expected)
                    self.assertEqual(printed.getvalue().splitlines().count(navigator.HEAD_END), 1)

        path = navigator.packet_path(self.run, active)
        measured_compact = navigator.printed_text(None, self.run, active, path, real_active, measure=lambda _value: 10**9)
        self.assertLessEqual(len(measured_compact.encode("utf-8")), navigator.ENVELOPE_LIMIT)
        measured_full = navigator.printed_text(
            None, self.run, active, path, real_active, measure=lambda _value: 10**9, full=True
        )
        self.assertEqual(measured_full, real_active + navigator.HEAD_END + "\n")

    def test_active_improve_packet_prints_full_under_limit_and_envelopes_past_limit(self):
        """Active-improve prompts remain complete under ENVELOPE_LIMIT and shrink safely past it."""
        import contextlib, io
        from unittest import mock
        state = self.state()
        while navigator.current_stage(state) != "spec":
            state = self.complete(state)
        waiting = navigator.apply(state, navigator.current_action(state)["id"], {"outcome": "done", "summary": "Fixture"})
        self.assertIsNotNone(waiting.get("active_improve"))
        store.write_record(self.run / "state.md", waiting)
        normal_improve = "ShipLoop navigator | improve | revision 1 | the spec result\n1. Run improve.\nKeepalive marker: SHIPLOOP-RUN run=r1 rev=1 dir=/tmp/r\n"
        with mock.patch.object(navigator, "render_with_fields", return_value=(normal_improve, {})):
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                navigator.emit(None, self.run, waiting)
        self.assertEqual(printed.getvalue(), normal_improve + navigator.HEAD_END + "\n")

        big_improve = (
            "ShipLoop navigator | improve | revision 1 | the spec result\n"
            "1. Run the improve skill on the spec result.\n"
            "2. When complete run complete.\n"
            + ("UNCONSUMED LINT JOURNAL (supporting): " + "j" * 300 + "\n") * 45
            + "Keepalive marker: SHIPLOOP-RUN run=r1 rev=1 dir=/tmp/r\n"
        )
        with mock.patch.object(navigator, "render_with_fields", return_value=(big_improve, {})):
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                navigator.emit(None, self.run, waiting)
        out = printed.getvalue()
        self.assertLessEqual(len(out.encode("utf-8")), navigator.ENVELOPE_LIMIT)
        self.assertIn("Full packet:", out)
        self.assertIn("Keepalive marker: SHIPLOOP-RUN run=", out)
        self.assertTrue(out.endswith(navigator.HEAD_END + "\n"))

    def test_unbounded_paths_follows_test_cases_and_spec_diff_spill_to_fields(self):
        """Large changed paths, followed requirements, spec_diff, and test_spec-keyed test_cases spill cleanly to RUN/fields/."""
        import contextlib, io
        from unittest import mock
        state = self.state()
        test_spec_action = None
        while navigator.current_stage(state) != "document":
            stage = navigator.current_stage(state)
            extra = {}
            if stage == "plan":
                extra["work_items"] = [{"id": "W1", "title": "Core widget"}]
            elif stage == "step-plan":
                extra["paths"] = [f"src/mod_{i:03d}.py" for i in range(120)]
                extra["follows"] = [f"R-{i}" for i in range(1, 200)]
            elif stage == "test-spec":
                test_spec_action = navigator.current_action(state)["id"]
                extra["test_cases"] = [
                    {
                        "id": f"TC-{i:03d}",
                        "criterion": f"C-{i:03d}",
                        "requirement": "R-1",
                        "oracle": ("oracle_check_" + "x" * 18 + " ") * 100,
                        "red": "failing detail " * 15,
                        "green": "passing detail " * 15,
                    }
                    for i in range(25)
                ]
            state = self.complete(state, **extra)
        # Seed a bulky R-1..R-30 text in follows via _entry_lines / follows formatting so follows exceeds FOLLOWS_PRINT,
        # mock changed_paths_or_reason > CHANGED_PATHS_PRINT, and seed spec_diff > SPEC_DIFF_PRINT.
        doc_action = navigator.current_action(state)["id"]
        spec_dir = self.repo / "docs" / "shiploop"
        spec_dir.mkdir(parents=True, exist_ok=True)
        (spec_dir / "spec.md").write_text(
            "".join(f"### R-{i}\nRequirement {i}: " + ("long requirement clause " * 20) + "\n\n" for i in range(1, 31)),
            encoding="utf-8",
        )
        big_spec_diff = "diff --git a/docs/shiploop/spec.md b/docs/shiploop/spec.md\n--- a/docs/shiploop/spec.md\n+++ b/docs/shiploop/spec.md\n@@ -1 +1,80 @@\n" + "".join(
            f"+### R-{i}\n+Clause {i} " + ("detail " * 15) + "\n" for i in range(1, 60)
        )
        store.write_record(self.run / "state.md", state)
        many_changed = [f"src/mod_{i:03d}.py" for i in range(250)]
        with mock.patch.object(navigator.item_scope, "changed_paths_or_reason", return_value=(many_changed, "")), \
                mock.patch.object(navigator.knowledge, "spec_diff", return_value=big_spec_diff), \
                contextlib.redirect_stdout(io.StringIO()):
            navigator.emit(None, self.run, state)
        packet = navigator.packet_path(self.run, state).read_text()
        field_dir = self.run / "fields"
        changed_file = field_dir / f"{doc_action}-changed-paths.md"
        step_plan_file = field_dir / f"{doc_action}-step-plan-paths.md"
        uncommitted_file = field_dir / f"{doc_action}-uncommitted-paths.md"
        follows_file = field_dir / f"{doc_action}-follows.md"
        spec_diff_file = field_dir / f"{doc_action}-spec-diff.md"
        cases_file = field_dir / f"{test_spec_action}-W1-test-cases.md"
        self.assertTrue(changed_file.is_file())
        self.assertTrue(step_plan_file.is_file())
        self.assertTrue(uncommitted_file.is_file())
        self.assertTrue(follows_file.is_file())
        self.assertTrue(spec_diff_file.is_file())
        self.assertTrue(cases_file.is_file())
        # Keyed by test-spec producer action ID (M4), never duplicated under document's consumer action ID.
        self.assertFalse((field_dir / f"{doc_action}-W1-test-cases.md").exists())
        self.assertIn("src/mod_249.py", changed_file.read_text().splitlines())
        self.assertIn("src/mod_119.py", step_plan_file.read_text().splitlines())
        self.assertIn("src/mod_249.py", uncommitted_file.read_text().splitlines())
        self.assertIn("### R-30", follows_file.read_text())
        self.assertIn("### R-59", spec_diff_file.read_text())
        self.assertIn("TC-024", cases_file.read_text())
        # Long oracle lines inside spilled field files are soft-wrapped below host 2,000-char Read caps (M3).
        self.assertTrue(all(len(line) <= fields.FIELD_WRAP_WIDTH for line in cases_file.read_text().splitlines()))
        self.assertIn("changed-paths.md", packet)
        self.assertIn("step-plan-paths.md", packet)
        self.assertIn("uncommitted-paths.md", packet)
        self.assertIn("follows.md", packet)
        self.assertIn("spec-diff.md", packet)
        self.assertIn(f"{test_spec_action}-W1-test-cases.md", packet)

    def test_active_improve_backfill_does_not_overwrite_existing_field_files(self):
        """H1: Improve backfill preserves frozen pre-stage RUN/fields inputs instead of overwriting with post-stage edits."""
        import contextlib, io
        state = self.state()
        while navigator.current_stage(state) != "document":
            extra = {}
            if navigator.current_stage(state) == "plan":
                extra["work_items"] = [{"id": "W1", "title": "Widget"}]
            elif navigator.current_stage(state) == "step-plan":
                extra["paths"] = ["src/a.py"]
                extra["follows"] = [f"R-{i}" for i in range(1, 35)]
            state = self.complete(state, **extra)
        doc_action = navigator.current_action(state)["id"]
        spec_dir = self.repo / "docs" / "shiploop"
        spec_dir.mkdir(parents=True, exist_ok=True)
        (spec_dir / "spec.md").write_text(
            "".join(f"### R-{i}\nInitial requirement {i}: " + ("clause " * 25) + "\n\n" for i in range(1, 35)),
            encoding="utf-8",
        )
        store.write_record(self.run / "state.md", state)
        with contextlib.redirect_stdout(io.StringIO()):
            navigator.emit(None, self.run, state)
        follows_file = self.run / "fields" / f"{doc_action}-follows.md"
        self.assertTrue(follows_file.is_file())
        pre_stage_content = follows_file.read_text()
        # Simulate document stage appending lines to KNOWLEDGE/spec.md before complete transitions into active_improve.
        (spec_dir / "spec.md").write_text(
            pre_stage_spec := ((spec_dir / "spec.md").read_text()
                               + "".join(f"### R-{i}\nAdded during document {i}: " + ("extra " * 25) + "\n\n"
                                         for i in range(31, 35))),
            encoding="utf-8",
        )
        self.assertTrue(pre_stage_spec)
        waiting = navigator.apply(state, doc_action, {"outcome": "done", "summary": "Updated docs"})
        self.assertIsNotNone(waiting.get("active_improve"))
        store.write_record(self.run / "state.md", waiting)
        with contextlib.redirect_stdout(io.StringIO()):
            navigator.emit(None, self.run, waiting)
        self.assertEqual(follows_file.read_text(), pre_stage_content)
        # When a producer field file is genuinely missing (e.g. seeded into Improve), backfill still materializes it.
        follows_file.unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            navigator.emit(None, self.run, waiting)
        self.assertTrue(follows_file.is_file())

    def test_paths_line_avoids_inverted_except_list_when_few_paths_changed(self):
        """H3: 2 changed paths out of 80 declared step-plan paths print plainly without spilling unchanged exceptions."""
        declared = [f"src/components/feature_{i:02d}/module_{i:02d}.py" for i in range(80)]
        changed = declared[:2]
        collector = {}
        line, spilled = navigator._paths_line(
            navigator.CHANGED_SINCE_BASE, changed, action_id="nav-test", field_name="changed-paths",
            allowed=declared, collector=collector,
        )
        self.assertFalse(spilled)
        self.assertEqual(collector, {})
        self.assertNotIn("step-plan paths except", line)
        self.assertIn(changed[0], line)
        self.assertIn(changed[1], line)

    def test_nonactive_done_and_blocked_envelopes_stay_within_envelope_limit(self):
        """H2/L4: Large done and blocked states stay <= ENVELOPE_LIMIT while preserving OWNER_RULE, callbacks, and reports."""
        state = self.state()
        while navigator.current_stage(state) != "plan":
            state = self.complete(state)
        state = self.complete(state, work_items=[{"id": "W1", "title": "Widget"}])
        # Drive to done, then augment spec defaults + revised step-plans so rendered full text > 8,000 B.
        while state["status"] != "done":
            st = navigator.current_stage(state)
            if st == "spec":
                state = self.complete(
                    state,
                    defaults=[
                        {"requirement": f"R-{i}", "question": f"How should feature {i} behave?",
                         "decided": f"Default choice {i} " + ("detail " * 15),
                         "alternative": f"Alt {i}", "reason": f"Safe default {i}"}
                        for i in range(1, 26)
                    ],
                )
            elif st == "step-plan":
                state = self.complete(state)
            else:
                state = self.complete(state)
        done_path = navigator.packet_path(self.run, state)
        done_full = navigator.render(None, self.run, state)
        done_env = navigator.printed_text(None, self.run, state, done_path, done_full)
        self.assertLessEqual(len(done_env.encode("utf-8")), navigator.ENVELOPE_LIMIT)
        self.assertIn("Lost context, or unsure?", done_env)
        self.assertIn("Report:", done_env)
        self.assertIn("Keepalive marker:", done_env)
        self.assertIn("This is agent-declared completion", done_env)
        self.assertTrue(done_env.endswith(navigator.HEAD_END + "\n"))

        # Blocked with 30 awaiting user steps > ENVELOPE_LIMIT full text
        blocked = self.state()
        blocked = navigator.apply(
            blocked,
            navigator.current_action(blocked)["id"],
            {
                "outcome": "blocked",
                "summary": "Waiting on user steps",
                "awaiting": {
                    "kind": "present",
                    "steps": [f"Step {i}: " + ("confirm configuration setting " * 10) for i in range(1, 35)],
                    "report": "Confirm when ready",
                    "no_default": "User must approve",
                },
            },
        )
        blk_path = navigator.packet_path(self.run, blocked)
        blk_full = navigator.render(None, self.run, blocked)
        blk_env = navigator.printed_text(None, self.run, blocked, blk_path, blk_full)
        self.assertLessEqual(len(blk_env.encode("utf-8")), navigator.ENVELOPE_LIMIT)
        self.assertIn("When they reply:", blk_env)
        self.assertIn("Keepalive marker:", blk_env)
        self.assertTrue(blk_env.endswith(navigator.HEAD_END + "\n"))

    def test_delegation_envelopes_for_agents_and_ask_agent_inner_stages(self):
        """H4: agents inner runs inline without fresh-worker cue; ask-agent opens with SERIAL_INNER_CONTEXT & hook compatibility."""
        import shiploop_status_hook as hook
        for route in ("agents", "ask-agent"):
            st = navigator.new_state(str(self.repo), "Build widget.", delegation=route)
            while navigator.current_stage(st) != "step-plan":
                extra = {"work_items": [{"id": "W1", "title": "Widget"}]} if navigator.current_stage(st) == "plan" else {}
                st = navigator.apply(st, navigator.current_action(st)["id"],
                                     {"outcome": "done", "summary": "Fixture", **extra})
                if st.get("active_improve"):
                    st = navigator.finish_improve(
                        st,
                        st["active_improve"]["action_id"],
                        {"classification": "trivial", "exit_assessment": "satisfied",
                         "continuation_assessment": "allowed", "evidence": "ok", "handoff": "done"},
                        None,
                    )
            path = navigator.packet_path(self.run, st)
            full = navigator.render(None, self.run, st)
            env = navigator.printed_text(None, self.run, st, path, full)
            self.assertLessEqual(len(env.encode("utf-8")), navigator.ENVELOPE_LIMIT)
            if route == "agents":
                self.assertNotIn("fresh worker context", env)
                self.assertTrue(env.startswith("ShipLoop navigator | step-plan |"))
                self.assertIn("Open and read ALL ", env)
            else:
                self.assertTrue(env.startswith("Execute the prompt in a fresh context."))
                self.assertIn("Pass " + str(path) + " to one fresh native worker", env)
                self.assertIn("Delegation: ask-agent (fresh worker context)", env)
            # Claude Code PostToolUse hook must still parse the compact envelope progress block on both routes.
            payload = {
                "tool_name": "Bash",
                "tool_input": {"command": f"python3 skills/shiploop/scripts/shiploop next --run-dir={self.run}"},
                "tool_response": {"stdout": env},
            }
            self.assertIsNotNone(hook.status_message(payload))

    def test_an_improve_printing_does_not_overwrite_the_producer_packet_that_was_sent(self):
        """A reviewed stage printed its producer packet and then the Improve child's at the same path, so after a run the
        producer packet of spec, test-strategy, plan, step-plan and test-spec could not be audited (10 of 46 visits)."""
        import contextlib, io
        state = self.state()
        while navigator.current_stage(state) != "spec":
            state = self.complete(state)
        action = navigator.current_action(state)["id"]
        store.write_record(self.run / "state.md", state)
        with contextlib.redirect_stdout(io.StringIO()):
            navigator.emit(None, self.run, state)
        producer = navigator.packet_path(self.run, state)
        sent = producer.read_text()
        waiting = navigator.apply(state, action, {"outcome": "done", "summary": "Synthetic packet fixture"})
        self.assertIsNotNone(waiting.get("active_improve"))
        store.write_record(self.run / "state.md", waiting)
        with contextlib.redirect_stdout(io.StringIO()):
            navigator.emit(None, self.run, waiting)
        improve = navigator.packet_path(self.run, waiting)
        self.assertNotEqual(improve, producer)
        self.assertEqual(producer.name, action + ".md")
        self.assertEqual(improve.name, navigator.improve_id(waiting) + "-bind.md")  # no card is bound yet: the bind packet
        self.assertEqual(producer.read_text(), sent)
        self.assertIn("Current action: Improve the completed spec result.",
                      navigator.improve_handoff_text(None, self.run, waiting))  # the handoff holds the detail (re-cut)

    def test_the_improve_bind_packet_keeps_its_own_file_when_improve_start_prints(self):
        """An Improve child prints two packets before the runtime starts: improve-bind (no card bound yet) and, once bound,
        the improve packet. Both went to <action>-improve.md, so the bind packet was lost on disk and could not be reviewed
        (packet compaction plan 2026-10-10, Phase 0; the producer-packet fix before it is 897733cb)."""
        import contextlib, io
        state = self.state()
        while navigator.current_stage(state) != "spec":
            state = self.complete(state)
        action = navigator.current_action(state)["id"]
        waiting = navigator.apply(state, action, {"outcome": "done", "summary": "Synthetic packet fixture"})
        child = waiting["active_improve"]
        self.assertIsNone(child["skill"])
        store.write_record(self.run / "state.md", waiting)
        with contextlib.redirect_stdout(io.StringIO()):
            navigator.emit(None, self.run, waiting)
        bind = navigator.packet_path(self.run, waiting)
        sent = bind.read_text()
        self.assertIn("improve-bind", sent)
        bound = dict(waiting)
        bound["active_improve"] = bridge.binding(waiting, action, navigator.current_stage(waiting),
                                                 child["seed_result"],
                                                 bridge.resolve_skill(str(ROOT / "skills/improve/SKILL.md")),
                                                 improve_action=child["improve_action"])
        navigator.validate(bound)
        store.write_record(self.run / "state.md", bound)
        with contextlib.redirect_stdout(io.StringIO()):
            navigator.emit(None, self.run, bound)
        start = navigator.packet_path(self.run, bound)
        self.assertNotEqual(start, bind)
        self.assertEqual(start.name, navigator.improve_id(bound) + ".md")
        self.assertEqual(bind.name, navigator.improve_id(waiting) + "-bind.md")
        self.assertEqual(bind.read_text(), sent)
        # Bound at the transition or by hand, the first packet is the two instructions: run the improve skill, then
        # improve-complete; there is no improve-bind step left in it (packet re-cut, 2026-10-11).
        started = start.read_text()
        self.assertIn("       ShipLoop Improve: " + str(navigator.improve_handoff_path(bound["active_improve"])), started)
        self.assertIn(" complete --run-dir=", started)
        self.assertIn("--action=" + navigator.improve_id(bound), started)
        self.assertNotIn("improve-complete", started)
        self.assertNotIn("improve-bind", started)
        # This state was bound by hand with no start behind it, so the packet may name the one route that works,
        # improve-start --restart-stopped; no other improve-start form (such as --opening) exists any more.
        self.assertTrue(all("--restart-stopped" in line for line in re.findall(r"improve-start[^\n]*", started)))

    def test_oversized_delivery_template_is_not_truncated_into_invalid_json(self):
        state = navigator.new_state(str(self.repo), "Observe local behavior.", delivery_contract=True)
        while navigator.current_stage(state) != "plan":
            state = self.complete(state)
        contract = {
            "consumer": "local CLI", "target": "local target", "behavior": "expected output",
            "candidate": "c" * 100_000, "operation": "local checks", "necessity": "not-required",
            "basis": "Explicit local-only request", "exclusions": [],
            "authority": {"status": "not-required", "kind": "request", "reference": "Local-only",
                          "target": "local target", "operation": "local checks"},
            "obligations": [{"id": "pre", "consumer": "local CLI", "target": "local target",
                             "kind": "pre-update", "phase": "system-test",
                             "expected": "Current local checks pass", "required": True},
                            {"id": "behavior", "consumer": "local CLI", "target": "local target",
                             "kind": "behavior", "phase": "release-verify",
                             "expected": "Observed output matches request", "required": True}],
        }
        state = self.complete(state, delivery_assessment={"kind": "contract", "contract": contract})
        while navigator.current_stage(state) != "system-test":
            state = self.complete(state)
        packet = self.cold_packet(state)
        self.assertIn("accepted (delivery_assessment records in history order)", packet)
        self.assertIn("does not waive any required observation", packet)
        result_text = packet.split("Result template:\n", 1)[1].split("\nCall this when done:", 1)[0]
        # The minimal fallback keeps the placeholder the script refuses, never
        # an empty list a worker could copy verbatim.
        self.assertEqual(store.loads(result_text), {"outcome": "done", "headline": navigator.HEADLINE_PLACEHOLDER,
                                                    "summary": "...",
                                                    "evidence_refs": [navigator.EVIDENCE_PLACEHOLDER]})
        self.assertIn(navigator.current_action(state)["id"], packet)


class FieldSpillTests(unittest.TestCase):
    """Plan F2: a required block prints a model-written field whole within its print budget, else what fits and the run
    file that holds it whole.  Nothing refuses a field for its length."""

    def test_a_field_that_fits_prints_whole_and_writes_no_file(self):
        self.assertEqual(fields.inline("Build it.", 700, "a", "S1-task"), fields.Shown(["Build it."], None))
        self.assertEqual(fields.block(["one", "two"], 7, 7, "a", "W1-concerns"), fields.Shown(["one", "two"], None))
        self.assertEqual(fields.path("step-plan-W1", "S1-task"), "fields/step-plan-W1-S1-task.md")

    def test_a_long_inline_field_prints_its_first_line_cut_and_names_the_file_holding_it_whole(self):
        text = "First line of the task.\n" + "detail " * 200
        shown = fields.inline(text, 40, "plan-1", "S1-task")
        self.assertEqual(len(shown.lines), 1)
        self.assertTrue(shown.lines[0].startswith("First line of the task."))
        self.assertIn("RUN/fields/plan-1-S1-task.md holds all " + f"{len(text):,}" + " characters", shown.lines[0])
        self.assertEqual(shown.file, ("fields/plan-1-S1-task.md", text.strip("\n") + "\n"))

    def test_a_long_block_prints_its_leading_lines_and_names_the_file_holding_every_line(self):
        lines = ["  row " + str(n) + " " + "r" * 40 for n in range(30)]
        size = len("\n".join(lines))
        shown = fields.block(lines, size, 300, "plan-1", "W1-concerns", indent="  ")
        printed, tail = shown.lines[:-1], shown.lines[-1]
        self.assertEqual(printed, lines[:len(printed)])
        self.assertTrue(0 < len(printed) < len(lines))
        self.assertIn("RUN/fields/plan-1-W1-concerns.md holds all 30 whole", tail)
        self.assertIn(f"{len(lines) - len(printed)} more lines not printed here", tail)
        self.assertEqual(shown.file, ("fields/plan-1-W1-concerns.md", "\n".join(lines) + "\n"))

    def test_the_first_line_of_a_block_is_cut_to_the_budget_when_it_alone_passes_it(self):
        shown = fields.block(["x" * 500, "y"], 501, 100, "a", "f")
        self.assertLessEqual(len(shown.lines[0]), 100)
        self.assertTrue(shown.lines[0].endswith("\u2026"))
        self.assertEqual(shown.file[1], "x" * 500 + "\ny\n")

    def test_a_multi_line_field_over_its_budget_prints_the_start_of_all_of_it_not_just_its_first_line(self):
        task = "Implement the loader:\n" + "\n".join("- bullet " + str(n) + " " + "w" * 40 for n in range(30))
        shown = fields.inline(task, 300, "plan-1", "S1-task")
        line = shown.lines[0]
        self.assertIn("- bullet 0", line)          # the second line of the field is printed too
        self.assertLessEqual(len(line.split(" (cut here:")[0]), 300)
        self.assertEqual(shown.file, ("fields/plan-1-S1-task.md", task + "\n"))

    def test_a_field_of_only_whitespace_over_its_budget_does_not_raise(self):
        shown = fields.inline("\n   \n" + " " * 50, 10, "plan-1", "S1-task")
        self.assertEqual(len(shown.lines), 1)
        self.assertIsNotNone(shown.file)

    def test_a_block_whose_label_alone_fits_still_prints_some_of_its_first_row(self):
        row = "  C1: " + "criterion text " * 100
        shown = fields.block(["  Serves (criteria):", row], len(row), 200, "plan-1", "S1-criteria", indent="    ", header=1)
        self.assertEqual(shown.lines[0], "  Serves (criteria):")
        self.assertTrue(shown.lines[1].startswith("  C1: criterion text"))
        self.assertLessEqual(len(shown.lines[1]), max(200, fields.MIN_SHOWN_CHARS))
        self.assertIn("RUN/fields/plan-1-S1-criteria.md holds all 2 whole", shown.lines[-1])
        self.assertEqual(shown.file[1], "\n".join(["  Serves (criteria):", row]) + "\n")

    def test_a_name_that_is_a_path_or_too_long_becomes_one_safe_component(self):
        for name in ("S1/../../../../outside", "S" * 230, "S1\0x", "..", "", ".hidden", "q/../nav-1-S1", "\u00e9"):
            with self.subTest(name=name[:20]):
                part = fields.component(name)
                self.assertTrue(part and "/" not in part and "\0" not in part and not part.startswith("."), part)
                self.assertLessEqual(len(part), fields.COMPONENT_MAX)
                relative = fields.path("nav-1", name + "-task")
                self.assertEqual(relative.count("/"), 1, relative)
                self.assertTrue(relative.startswith("fields/") and relative.endswith(".md"))
        self.assertEqual(fields.component("S1-task"), "S1-task")      # a safe name is kept as it is
        self.assertNotEqual(fields.component("a/b"), fields.component("a_b"))   # two names never share a file


# Every numeric limit in skills/shiploop/scripts, by kind (plan F2).  A "print budget" is the size up to which a required
# block prints a model-written field by value; past it the block prints what fits and the field's RUN/fields file holds
# it whole.  A "display cut" shortens what a reader sees and says where the rest is.  A "guard" protects a reader from a
# runaway or binary file.  No kind is a refusal of the model's own text: the gates accept a field of any length.
LIMIT_KINDS = {
    "shiploop_concerns.ROWS_PRINT": "print budget",
    "shiploop_defaults.ROWS_PRINT": "print budget",
    "shiploop_fields.MIN_SHOWN_CHARS": "display cut",
    "shiploop_fields.FIELD_WRAP_WIDTH": "display cut",
    "shiploop_fields.COMPONENT_MAX": "guard",
    "shiploop_navigator.STEP_TASK_PRINT": "print budget",
    "shiploop_navigator.STEP_PROOF_PRINT": "print budget",
    "shiploop_navigator.STEP_CRITERIA_PRINT": "print budget",
    "shiploop_navigator.CHANGED_PATHS_PRINT": "print budget",
    "shiploop_navigator.FOLLOWS_PRINT": "print budget",
    "shiploop_navigator.TEST_CASES_PRINT": "print budget",
    "shiploop_navigator.SPEC_DIFF_PRINT": "print budget",
    "shiploop_test_layers.LINES_PRINT": "print budget",
    "shiploop_context_index.SUMMARY_LIMIT": "display cut",
    "shiploop_context_index.PLAN_SUMMARY_LIMIT": "display cut",
    "shiploop_expectations.OUTPUT_LIMIT": "display cut",
    "shiploop_lint.PAGE_BYTES": "display cut",
    "shiploop_narrative.NARRATIVE_LIMIT": "display cut",
    "shiploop_navigator.ENVELOPE_LIMIT": "display cut",
    "shiploop_navigator.PAGINATION_BYTES": "display cut",
    "shiploop_navigator.PAGINATION_LINES": "display cut",
    "shiploop_navigator.PRINT_LIMIT": "legacy diagnostic threshold",
    "shiploop_navigator.HEAD_LIMIT": "legacy compact-head helper",
    "shiploop_navigator.HEADLINE_SHOWN": "display cut",
    "shiploop_navigator._REQUIREMENT_LINE_LIMIT": "display cut",
    "shiploop_packet_format._CONTENTS_LINES": "display cut",
    "shiploop_owner_notes.NOTE_LIMIT": "display cut",
    "shiploop_owner_notes.BLOCK_LIMIT": "display cut",
    "shiploop_owner_notes.DETAIL_SHOWN": "display cut",
    "shiploop_protocol.OUTPUT_LIMIT": "display cut",
    "shiploop_skill_calls.ARGS_LIMIT": "display cut",
    "shiploop_test_counts.INSIDE_CHARS": "display cut",
    "shiploop_test_loop.TAIL_CHARS": "display cut",
    "shiploop_trace.TEXT_LIMIT": "display cut",
    "shiploop_trace.PAGE_PACKET_LIMIT": "display cut",
    "shiploop_trace.FIELD_LIMIT": "display cut",
    "shiploop_trace.ANSWER_LIMIT": "display cut",
    "shiploop_lint.MAX_FILE_BYTES": "guard",
    "shiploop_lint.DIFF_CELL_CAP": "guard",
    "shiploop_hub_model._MAX_ARTIFACT_BYTES": "guard",
    "shiploop_hub_model._MAX_SMALL_RECORD_BYTES": "guard",
    "shiploop_mutation.MAX_FILE_BYTES": "guard",
    "shiploop_planning_revision._MAX_ARCHIVE_BYTES": "guard",
    "shiploop_planning_status._MAX_META_BYTES": "guard",
    "shiploop_planning_status._MAX_RECEIPT_BYTES": "guard",
    "shiploop_progress_data._MAX_STATE_BYTES": "guard",
    "shiploop_progress_data._MAX_DOCUMENT_BYTES": "guard",
    "shiploop_progress_data._MAX_REPORT_BYTES": "guard",
    "shiploop_registry._MAX_CONTROL_BYTES": "guard",
    "shiploop_registry._MAX_STATE_BYTES": "guard",
    "shiploop_story.STREAM_BYTES": "guard",
    "shiploop_story.EVIDENCE_BYTES": "guard",
    "shiploop_story.STORY_ROWS": "display cut",
    "shiploop_store.OBSERVATION_JSON_DEPTH": "guard",
    "shiploop_testing_status._MAX_PROOF_BYTES": "guard",
    "shiploop_standalone_improve._MAX_BYTES": "guard",
    "shiploop_trace.TRACE_LIMIT": "guard",
    "shiploop_trace.PAGE_TEXT_LIMIT": "guard",
    "shiploop_trace.SPEC_LIMIT": "guard",
}
_LIMIT_NAME = re.compile(r"(LIMIT|CAP|MAX|PRINT|SHOWN|CHARS|BYTES|BUDGET|ROWS|LINES|WIDTH|PAGE|TAIL|HEAD|SIZE|DEPTH|COUNT)$")


def _number(node):
    """The number a constant expression holds (a literal, or literals joined by * + - **), else None."""
    try:
        value = ast.literal_eval(node)
    except Exception:
        value = None
    if isinstance(node, ast.BinOp):
        left, right = _number(node.left), _number(node.right)
        if left is not None and right is not None:
            value = {ast.Mult: lambda: left * right, ast.Add: lambda: left + right, ast.Sub: lambda: left - right,
                     ast.Pow: lambda: left ** right}.get(type(node.op), lambda: None)()
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def numeric_limits():
    """``{module.NAME: value}`` for every module-level size constant of 20 or more in the shiploop scripts."""
    found = {}
    for path in sorted(SCRIPTS.glob("shiploop_*.py")):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            targets = (node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign)
                       and node.value is not None else [])
            value = _number(node.value) if targets else None
            for target in targets:
                if isinstance(target, ast.Name) and target.id.isupper() or (
                        isinstance(target, ast.Name) and target.id.lstrip("_").isupper()):
                    if value is not None and value >= 20 and _LIMIT_NAME.search(target.id):
                        found[path.stem + "." + target.id] = value
    return found


# Inline length checks against a literal of 80 or more, which a scan of module constants cannot see.  Each is a display route
# (the text goes to a file or is cut, never refused), not a refusal of the model's text.
INLINE_LENGTH_CHECKS = {
    ("shiploop_navigator.py", 6000): "a result template too long to print inline goes to the file that holds it",
    ("shiploop_improve_flow.py", 6000): "an Improve seed too long to print inline goes to the file that holds it",
    ("shiploop_navigator.py", 16384): "an oversized derived completion hint uses existing next recovery; no submission or loop is refused",
    ("shiploop_progress_data.py", 280): "the progress view cuts an event summary",
    ("shiploop_trace.py", 160): "the trace cuts a headline",
}


def inline_length_checks():
    """``{(module file, literal): count}`` for each ``len(x) > N`` style comparison with a literal N of 80 or more."""
    found = {}
    for path in sorted(SCRIPTS.glob("shiploop_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Compare) and isinstance(node.left, ast.Call) and getattr(node.left.func, "id", "") == "len":
                for op, comparator in zip(node.ops, node.comparators):
                    if (isinstance(comparator, ast.Constant) and isinstance(comparator.value, int)
                            and not isinstance(comparator.value, bool) and comparator.value >= 80
                            and isinstance(op, (ast.Gt, ast.GtE, ast.Lt, ast.LtE))):
                        key = (path.name, comparator.value)
                        found[key] = found.get(key, 0) + 1
    return found


class SizeLimitInventoryTests(unittest.TestCase):
    """Plan F2 done-when: every numeric limit has a kind, and a new refusing cap on model text fails here."""

    def test_every_numeric_limit_in_the_scripts_has_a_kind(self):
        found = numeric_limits()
        self.assertEqual(sorted(set(found) - set(LIMIT_KINDS)), [],
                         "a new size constant: add it to LIMIT_KINDS as a print budget (a field spills to a RUN/fields "
                         "file past it), a display cut (the cut names the rest) or a guard (a runaway file); never as "
                         "a limit the gates refuse the model's own text for")
        self.assertEqual(sorted(set(LIMIT_KINDS) - set(found)), [], "a limit left LIMIT_KINDS stale: remove its row")

    def test_no_inline_length_check_is_a_new_cap(self):
        """A cap written inline (``if len(text) > 700:``) escapes the constant scan; each one is listed with its reason."""
        self.assertEqual(sorted(set(inline_length_checks()) - set(INLINE_LENGTH_CHECKS)), [],
                         "a new inline length check: if it refuses the model's text for its length, spill the text to a "
                         "RUN/fields file instead (shiploop_fields); if it is a display route, list it in INLINE_LENGTH_CHECKS")
        self.assertEqual(sorted(set(INLINE_LENGTH_CHECKS) - set(inline_length_checks())), [], "remove the stale row")

    def test_no_gate_refuses_the_models_text_for_its_length(self):
        """The refusals the D7 before-runs counted (3-5 per run) stated the size and a limit; none remains."""
        phrases = re.compile(r"the limit is|keep it within|characters? (?:together|long); (?:the )?limit|passes the limit")
        offenders = []
        for path in sorted(SCRIPTS.glob("shiploop_*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and phrases.search(node.value):
                    offenders.append(path.name + ":" + str(node.lineno) + " " + node.value[:80])
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
