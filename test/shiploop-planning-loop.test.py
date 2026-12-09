#!/usr/bin/env python3
"""Hermetic tests for ShipLoop's experiment-driven planning loop, intake experiment handoff,
and vertical end-to-end-first slicing with rolling-wave concerns.

Covers Sequences A, B, and C through the real ShipLoop CLI and bundled Until Loop runtime:
- Sequence A: `plan` runs inside its own script-written Until Loop (multi-iteration isolated
  experiments under `RUN/experiments/`, zero-experiment iteration-1 fast path, `Plan Improve`
  preserved under `--planning-review stage`, `--planning-review none` advancing to `prepare`,
  and cached `shiploop check` answers rechecking experiment evidence existence at `complete`).
- Sequence B: `intake` questions with `route: "experiment"` are quoted in `research` and
  `plan` packets, strictly enforced at `plan`'s gate, and linked via optional `"question"` and
  probed `"effect"` fields on `plan` assumptions.
- Sequence C: optional work-item `slice` (`spine | enrich | prerequisite | corrective`),
  rolling-wave `"deferred"` concerns allowed only after `W1`, vertical-first `plan`/`step-plan`
  prompts, and `reflect-and-revise` progressive enrichment into `W2`.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import state_home

state_home.isolate()

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "skills/shiploop"
CLI = PACKAGE / "scripts/shiploop"
CARD = ROOT / "skills/improve/SKILL.md"
sys.path.insert(0, str(PACKAGE / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import shiploop_assumptions as assumptions  # noqa: E402
import shiploop_concerns as concerns  # noqa: E402
import shiploop_inner_fixture as fx  # noqa: E402
import shiploop_loop_support as loop_support  # noqa: E402
import shiploop_loops as loops  # noqa: E402
import shiploop_narrative as narrative  # noqa: E402
import shiploop_navigator as nav  # noqa: E402
import shiploop_progress_data as progress_data  # noqa: E402
import shiploop_progress_render as progress_render  # noqa: E402
import shiploop_store as store  # noqa: E402


def _git(repo: Path, env: dict[str, str], *argv: str) -> str:
    done = subprocess.run(["git", *argv], cwd=repo, env=env, capture_output=True, text=True, check=True)
    return done.stdout


class PlanningLoopCliBase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(prefix="shiploop-planning-loop-")
        self.addCleanup(self._temp.cleanup)
        self.base = Path(self._temp.name).resolve()
        self.env = {**os.environ, "SHIPLOOP_PROGRESS": "off"}

    def init_repo(self, name: str = "repo") -> Path:
        repo = self.base / name
        repo.mkdir()
        (repo / "app.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
        _git(repo, self.env, "init", "-q")
        _git(repo, self.env, "add", ".")
        _git(repo, self.env, "-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "init")
        return repo

    def cli(self, *argv: object, status: int = 0) -> subprocess.CompletedProcess[str]:
        done = subprocess.run([sys.executable, "-B", str(CLI), *map(str, argv)],
                              cwd=self.base, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, status, done.stdout + done.stderr)
        return done

    @staticmethod
    def saved(run_dir: Path) -> dict:
        return store.read_record(run_dir / "state.md")

    def init_run(self, repo: Path, name: str = "run", *, planning_review: str = "stage",
                 prompt: str = "Build an API and CLI with a thin working spine first, then enrich.") -> Path:
        run_dir = self.base / name
        extra = ("--improve-skill", CARD) if planning_review == "none" else ()
        self.cli("init", "--repo", repo, "--run-dir", run_dir, f"--prompt={prompt}",
                 "--planning-review", planning_review, "--lint", "off", *extra)
        return run_dir

    def write_result(self, run_dir: Path, result: dict) -> tuple[str, Path]:
        state = self.saved(run_dir)
        action = nav.current_action(state)["id"]
        path = run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(parents=True, exist_ok=True)
        store.write_record(path, result)
        return action, path

    def complete_stage(self, run_dir: Path, result: dict, *, status: int = 0) -> subprocess.CompletedProcess[str]:
        action, path = self.write_result(run_dir, result)
        return self.cli("complete", "--run-dir", run_dir, "--action", action, "--result", path, status=status)

    def advance_to_plan(self, repo: Path, run_dir: Path, *, intake_questions: list[dict] | None = None) -> None:
        """Advance intake -> discovery -> research -> spec -> test-strategy cleanly (pure finish_improve on stage mode)."""
        state = self.saved(run_dir)
        # 1. intake
        intake_res = fx.fixture_intake(state, {"outcome": "done", "summary": "Mapped request."})
        if intake_questions is not None:
            intake_res["question_categories"] = [
                {"id": f"K{n}", "applies": "yes" if n == 1 else "no",
                 **({} if n == 1 else {"reason": "n/a"})}
                for n in range(1, 13)
            ]
            intake_res["questions"] = intake_questions
        self.complete_stage(run_dir, intake_res)
        # 2. discovery
        (repo / "docs" / "shiploop").mkdir(parents=True, exist_ok=True)
        (repo / "docs" / "shiploop" / "environment.md").write_text("# Environment\n\n## Commands\n- python3 -m unittest\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Discovered baseline.", **fx.fixture_discovery()})
        # 3. research
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Researched unknowns."})
        # 4. spec
        spec_path = repo / "docs" / "shiploop" / "spec.md"
        spec_path.write_text("# Spec\n\n## R-1\nThin vertical end-to-end spine works.\n\n## R-2\nRich filtering and export.\n", encoding="utf-8")
        self.complete_stage(run_dir, {
            "outcome": "done", "summary": "Defined R-1 and R-2.",
            "primary": ["R-1", "R-2"],
            "defaults": [],
            "evidence_refs": [str(spec_path)],
        })
        state = self.saved(run_dir)
        if state.get("active_improve") is not None:
            state = nav.finish_improve(state, state["active_improve"]["action_id"], {"summary": "Synthetic review."})
            nav.save(run_dir, state)
        # 5. test-strategy
        (repo / "docs" / "shiploop" / "architecture.md").write_text(
            "# Architecture\n\n## Decisions\n\n### AD-1\nUse Python stdlib.\n", encoding="utf-8")
        self.complete_stage(run_dir, {
            "outcome": "done", "summary": "Planned test layers.",
            **fx.fixture_test_layers(),
            "evidence_refs": [str(repo / "docs" / "shiploop" / "environment.md")],
        })
        state = self.saved(run_dir)
        if state.get("active_improve") is not None:
            before = state
            after = nav.finish_improve(state, state["active_improve"]["action_id"], {"summary": "Synthetic review."})
            nav.accept_effects(None, run_dir, before, after, action_id=before["active_improve"]["action_id"])
        self.assertEqual(self.saved(run_dir)["stage"], "plan")


class PlanUntilLoopTests(PlanningLoopCliBase):
    """Sequence A: script-written Until Loop at `plan` driving isolated experiments."""

    def test_plan_contract_determinism_and_isolated_sandbox_scope(self) -> None:
        repo = self.init_repo()
        run_dir = self.init_run(repo)
        self.advance_to_plan(repo, run_dir)
        state = self.saved(run_dir)
        action = state["action"]["id"]
        self.assertEqual(loops.cursor(state), ("plan", action, None))
        contract_file = run_dir / loops.contract_path(action)
        self.assertTrue(contract_file.is_file(), "plan entry must write its loop contract")
        rebuilt = loops.contract(run_dir, state, action)
        self.assertEqual(json.loads(contract_file.read_text(encoding="utf-8")), rebuilt)
        self.assertIn(str(run_dir / "experiments"), rebuilt["work"])
        self.assertIn(str(run_dir / "experiments"), rebuilt["context"]["scope"])
        self.assertIn("Change no product file", rebuilt["context"]["scope"])
        self.assertIn("no iteration limit", rebuilt["repeat_condition"])

    def test_plan_multi_iteration_experiment_loop_parks_at_plan_improve(self) -> None:
        repo = self.init_repo()
        run_dir = self.init_run(repo, planning_review="stage")
        self.advance_to_plan(repo, run_dir)
        state = self.saved(run_dir)
        action = state["action"]["id"]

        # Without running the loop, complete is refused.
        refused = self.complete_stage(run_dir, {
            "outcome": "done", "summary": "Provisional plan.",
            "work_items": [{"id": "W1", "title": "Spine", "slice": "spine", "follows": ["R-1", "R-2"], "context": "End to end."}],
            "concerns": fx.no_concerns_map(["W1"]),
            "assumptions": [],
        }, status=2)
        self.assertIn("the plan loop has not run", refused.stdout + refused.stderr)

        # Start the real bundled Until Loop runtime from ShipLoop's contract.
        contract_file = run_dir / loops.contract_path(action)
        receipt = loops.receipt_path(run_dir, action)
        bound = loops.runtime(state)
        started = subprocess.run(
            [sys.executable, bound["runtime_cli"], "start", "--receipt", str(receipt), "--directory", str(receipt.parent)],
            input=contract_file.read_text(encoding="utf-8"), text=True, capture_output=True, check=True,
        )
        packet = json.loads(started.stdout)
        self.assertEqual(packet["status"], "active")

        # Iteration 1: isolated experiment 1 in RUN/experiments/exp-1/ reveals a material change -> continue loop.
        exp1 = run_dir / "experiments" / "exp-1" / "output.txt"
        exp1.parent.mkdir(parents=True, exist_ok=True)
        exp1.write_text("experiment 1 observed: streaming required\n", encoding="utf-8")
        step1 = subprocess.run(
            list(packet["done_argv"]),
            input=json.dumps({
                "classification": "non-trivial", "exit_assessment": "unsatisfied",
                "continuation_assessment": "allowed",
                "evidence": f"Ran exp-1 saved at {exp1}; one more probe needed.",
                "handoff": "Run exp-2 to verify chunk boundary behaviour.",
            }),
            text=True, capture_output=True, check=True,
        )
        packet2 = json.loads(step1.stdout)
        self.assertEqual(packet2["status"], "active")
        self.assertEqual(packet2["progress"]["action_number"], 2)

        # Iteration 2: isolated experiment 2 confirms refined plan; `shiploop check` says yes; close loop satisfied.
        exp2 = run_dir / "experiments" / "exp-2" / "output.txt"
        exp2.parent.mkdir(parents=True, exist_ok=True)
        exp2.write_text("experiment 2 observed: chunk size 64KB works\n", encoding="utf-8")
        plan_result = {
            "outcome": "done",
            "headline": "Vertical plan clarified by two isolated experiments.",
            "summary": "Clarified architecture from exp-1 and exp-2.",
            "evidence_refs": [str(receipt), str(exp1), str(exp2)],
            "work_items": [
                {"id": "W1", "title": "Thin vertical spine", "slice": "spine", "follows": ["R-1", "AD-1"], "context": "E2E smoke check inside W1."},
                {"id": "W2", "title": "Filtering and export enrichments", "slice": "enrich", "follows": ["R-2"], "context": "Enrich W1 spine."},
            ],
            "concerns": {"W1": fx.no_concerns_map(["W1"])["W1"], "W2": "deferred"},
            "assumptions": [
                {"id": "A1", "assumption": "Streaming chunks work across pipe", "disposition": "probed",
                 "check": "python3 -c 'print(64)'", "evidence": [str(exp1), str(exp2)],
                 "effect": "Switched W1 transport to streaming 64KB chunks."},
            ],
        }
        _, draft_path = self.write_result(run_dir, plan_result)
        checked = self.cli("check", "--run-dir", run_dir, "--action", action, "--result", draft_path)
        self.assertIn("the check says yes for plan", checked.stdout)

        step2 = subprocess.run(
            list(packet2["done_argv"]),
            input=json.dumps({
                "classification": "non-trivial", "exit_assessment": "satisfied",
                "continuation_assessment": "allowed",
                "evidence": f"Both exp-1 ({exp1}) and exp-2 ({exp2}) folded into plan; shiploop check said yes.",
                "handoff": "Plan ready for submission and Plan Improve review.",
            }),
            text=True, capture_output=True, check=True,
        )
        terminal = json.loads(step2.stdout)
        self.assertEqual(terminal["status"], "complete")
        self.assertEqual(terminal["progress"]["action_number"], 2)

        # Submit complete -> accepted and parked at Plan Improve (Improve sequence preserved!).
        self.cli("complete", "--run-dir", run_dir, "--action", action, "--result", draft_path)
        after = self.saved(run_dir)
        self.assertIsNotNone(after["active_improve"])
        self.assertEqual(after["active_improve"]["stage"], "plan")
        self.assertEqual(after["active_improve"]["seed_result"]["assumptions"][0]["effect"],
                         "Switched W1 transport to streaming 64KB chunks.")
        # Product checkout untouched by isolated experiments.
        self.assertEqual(_git(repo, self.env, "status", "--porcelain", "--", "app.py").strip(), "")

    def test_plan_zero_experiment_fast_path_under_planning_review_none(self) -> None:
        repo = self.init_repo()
        run_dir = self.init_run(repo, planning_review="none")
        self.advance_to_plan(repo, run_dir)
        # Packet includes the Until Loop and Experiment sandbox even under --planning-review none.
        pkt = self.cli("next", "--run-dir", run_dir, "--full").stdout
        self.assertIn("Until Loop (no iteration limit", pkt)
        self.assertIn("Experiment sandbox: RUN/experiments/<exp-id>/", pkt)

        receipt = loop_support.finish_loop(run_dir, note="zero experiments needed")
        self.assertEqual(json.loads(receipt.read_text(encoding="utf-8"))["progress"]["action_number"], 1)
        self.complete_stage(run_dir, {
            "outcome": "done",
            "headline": "Single-item plan needing zero experiments.",
            "summary": "Evidence already sufficient; no experiments needed.",
            "evidence_refs": [str(receipt)],
            "work_items": [{"id": "W1", "title": "Cohesive change", "follows": ["R-1", "R-2"], "context": "Single slice."}],
            "concerns": fx.no_concerns_map(["W1"]),
            "assumptions": [],
        })
        after = self.saved(run_dir)
        self.assertIsNone(after.get("active_improve"))
        self.assertEqual(after["stage"], "prepare")

    def test_deleted_experiment_output_not_masked_by_cached_check_yes(self) -> None:
        repo = self.init_repo()
        run_dir = self.init_run(repo, planning_review="none")
        self.advance_to_plan(repo, run_dir)
        exp = run_dir / "experiments" / "exp-temp" / "out.txt"
        exp.parent.mkdir(parents=True, exist_ok=True)
        exp.write_text("ok\n", encoding="utf-8")
        receipt = loop_support.finish_loop(run_dir)
        action, draft = self.write_result(run_dir, {
            "outcome": "done", "headline": "Probed.", "summary": "Probed.",
            "evidence_refs": [str(receipt)],
            "work_items": [{"id": "W1", "title": "Work", "follows": ["R-1", "R-2"]}],
            "concerns": fx.no_concerns_map(["W1"]),
            "assumptions": [{"id": "A1", "assumption": "X holds", "disposition": "probed",
                             "check": "echo ok", "evidence": [str(exp)], "effect": "Confirmed X."}],
        })
        self.cli("check", "--run-dir", run_dir, "--action", action, "--result", draft)
        exp.unlink()
        refused = self.cli("complete", "--run-dir", run_dir, "--action", action, "--result", draft, status=2)
        self.assertIn("does not exist", refused.stdout + refused.stderr)


class IntakeExperimentHandoffTests(PlanningLoopCliBase):
    """Sequence B: intake route='experiment' questions carried to research/plan and enforced."""

    def test_intake_experiment_questions_quoted_and_enforced(self) -> None:
        repo = self.init_repo()
        run_dir = self.init_run(repo, planning_review="none")
        questions = [
            {"id": "Q1", "category": "K1", "question": "Does SQLite WAL allow concurrent readers?",
             "changes": "Storage locking architecture", "route": "experiment",
             "default": "Use single connection", "blocks": "plan"},
            {"id": "Q2", "category": "K2", "question": "Which Python version is installed?",
             "changes": "Syntax floor", "route": "research",
             "default": "Python 3.11", "blocks": "spec"},
        ]
        # Advance intake -> discovery -> research and verify research packet quotes Q1 (not Q2).
        state = self.saved(run_dir)
        intake_res = fx.fixture_intake(state, {"outcome": "done", "summary": "Mapped request."})
        intake_res["question_categories"] = [
            {"id": f"K{n}", "applies": "yes" if n <= 2 else "no", **({} if n <= 2 else {"reason": "n/a"})}
            for n in range(1, 13)
        ]
        intake_res["questions"] = questions
        self.complete_stage(run_dir, intake_res)
        (repo / "docs" / "shiploop").mkdir(parents=True, exist_ok=True)
        (repo / "docs" / "shiploop" / "environment.md").write_text("# Environment\n\n## Commands\n- python3 -m unittest\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Discovered baseline.", **fx.fixture_discovery()})
        research_pkt = self.cli("next", "--run-dir", run_dir, "--full").stdout
        self.assertIn("Q1: Does SQLite WAL allow concurrent readers?", research_pkt)
        self.assertNotIn("Q2: Which Python version", research_pkt)

        # Continue to plan.
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Researched Q2."})
        spec_path = repo / "docs" / "shiploop" / "spec.md"
        spec_path.write_text("# Spec\n\n## R-1\nSpine works.\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Spec.", "primary": ["R-1"],
                                      "defaults": [], "evidence_refs": [str(spec_path)]})
        (repo / "docs" / "shiploop" / "architecture.md").write_text("# Architecture\n\n## Decisions\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Strategy.", **fx.fixture_test_layers(),
                                      "evidence_refs": [str(repo / "docs" / "shiploop" / "environment.md")]})

        plan_pkt = self.cli("next", "--run-dir", run_dir, "--full").stdout
        self.assertIn("Q1: Does SQLite WAL allow concurrent readers?", plan_pkt)
        self.assertIn('"question": "<Qid>"', plan_pkt)

        receipt = loop_support.finish_loop(run_dir)
        # Missing Q1 link is refused.
        refused = self.complete_stage(run_dir, {
            "outcome": "done", "headline": "Plan.", "summary": "Plan.",
            "evidence_refs": [str(receipt)],
            "work_items": [{"id": "W1", "title": "Work", "follows": ["R-1"]}],
            "concerns": fx.no_concerns_map(["W1"]),
            "assumptions": [],
        }, status=2)
        self.assertIn("Q1", refused.stdout + refused.stderr)

        # Linking Q1 with saved probe output and effect succeeds.
        probe_out = run_dir / "experiments" / "wal-probe" / "out.txt"
        probe_out.parent.mkdir(parents=True, exist_ok=True)
        probe_out.write_text("WAL concurrent read succeeded\n", encoding="utf-8")
        self.complete_stage(run_dir, {
            "outcome": "done", "headline": "Plan.", "summary": "Plan with WAL verified.",
            "evidence_refs": [str(receipt), str(probe_out)],
            "work_items": [{"id": "W1", "title": "Work", "follows": ["R-1"]}],
            "concerns": fx.no_concerns_map(["W1"]),
            "assumptions": [{"id": "A1", "question": "Q1", "assumption": "SQLite WAL supports concurrent readers",
                             "disposition": "probed", "check": "python3 wal_probe.py",
                             "evidence": [str(probe_out)], "effect": "Enabled WAL mode in W1 storage."}],
        })
        self.assertEqual(self.saved(run_dir)["stage"], "prepare")

    def test_assumption_field_guards(self) -> None:
        with self.assertRaisesRegex(assumptions.AssumptionError, "question is only for a plan assumption"):
            assumptions.canonical([{"id": "A1", "question": "Q1", "assumption": "x", "disposition": "open",
                                    "settle": "s", "reason": "r", "due_stage": "system-test"}], "test-spec")
        with self.assertRaisesRegex(assumptions.AssumptionError, "intake question ID"):
            assumptions.canonical([{"id": "A1", "question": "bad", "assumption": "x", "disposition": "evidenced",
                                    "evidence": ["https://example.test/doc"]}], "plan")
        with self.assertRaisesRegex(assumptions.AssumptionError, "effect is only for a probed assumption at plan"):
            assumptions.canonical([{"id": "A1", "assumption": "x", "disposition": "evidenced",
                                    "evidence": ["https://example.test/doc"], "effect": "nope"}], "plan")
        rows = assumptions.canonical([{
            "id": "A1", "question": "Q1", "assumption": "x", "disposition": "probed",
            "check": "cmd", "evidence": ["https://example.test/out"], "effect": "Confirmed.",
        }], "plan")
        self.assertEqual((rows[0]["question"], rows[0]["effect"]), ("Q1", "Confirmed."))


class VerticalSlicingAndRollingWaveTests(unittest.TestCase):
    """Sequence C: slice metadata, rolling-wave deferred concerns, vertical step-plan & reflect-and-revise."""

    def test_work_item_slice_normalisation(self) -> None:
        rows = nav._normalise_work_items([
            {"id": "W1", "title": "Spine", "slice": "spine", "follows": ["R-1"]},
            {"id": "W2", "title": "Enrich", "slice": "enrich", "follows": ["R-2"]},
            {"id": "W3", "title": "No slice still works"},
        ], allow_empty=False)
        self.assertEqual([r.get("slice") for r in rows], ["spine", "enrich", None])
        with self.assertRaisesRegex(nav.NavigatorError, "slice must be one of"):
            nav._normalise_work_items([{"id": "W1", "title": "Bad", "slice": "horizontal"}], allow_empty=False)

    def test_rolling_wave_concerns_forbid_deferred_on_first_item_and_support_later_items(self) -> None:
        w1_rows = fx.no_concerns_map(["W1"])["W1"]
        # Single-item deferred -> refused.
        with self.assertRaisesRegex(concerns.ConcernError, "cannot defer concerns"):
            concerns.check_plan(concerns.canonical_plan({"W1": "deferred"}), ["W1"])
        # Multi-item with W1 deferred -> refused.
        with self.assertRaisesRegex(concerns.ConcernError, "cannot defer concerns"):
            concerns.check_plan(concerns.canonical_plan({"W1": "deferred", "W2": w1_rows}), ["W1", "W2"])
        # Multi-item with W1 mapped and W2 deferred -> accepted.
        plan_map = concerns.canonical_plan({"W1": w1_rows, "W2": "deferred"})
        concerns.check_plan(plan_map, ["W1", "W2"])
        self.assertEqual(concerns.owned_rows(plan_map, "W2"), [])
        self.assertEqual(concerns.handoff_rows(plan_map, "W2", "test"), [])
        valid_ids = ", ".join(concerns.CONCERN_IDS)
        expected_shape = '[{"id": "<concern>", "steps": ["S1"]}]'
        lines = concerns.packet_lines(plan_map, "W2")
        self.assertEqual(len(lines), 1)
        self.assertIn("deferred at plan (rolling-wave enrichment)", lines[0])
        self.assertIn(expected_shape, lines[0])
        self.assertIn(valid_ids, lines[0])
        self.assertIn("(or pass []/omit", lines[0])
        post_lines = concerns.packet_lines(plan_map, "W3")
        self.assertEqual(len(post_lines), 1)
        self.assertIn("post-plan item W3", post_lines[0])
        self.assertIn(expected_shape, post_lines[0])
        self.assertIn(valid_ids, post_lines[0])
        with self.assertRaisesRegex(
            concerns.ConcernError,
            rf"unknown concern 'bogus' \(key must be \"id\"\); the concerns are {valid_ids}",
        ):
            concerns.canonical_step_plan([{"id": "bogus", "steps": ["S1"]}])
        # Step-plan for deferred W2 succeeds with no mapped concerns OR optional step-mapped concerns,
        # while still refusing unknown step IDs.
        concerns.check_step_plan([], concerns.owned_rows(plan_map, "W2"), ["S1"], "W2", deferred=True)
        concerns.check_step_plan([{"id": "security", "steps": ["S1"]}],
                                 concerns.owned_rows(plan_map, "W2"), ["S1"], "W2", deferred=True)
        with self.assertRaisesRegex(concerns.ConcernError, "names steps the result does not list"):
            concerns.check_step_plan([{"id": "security", "steps": ["S99"]}],
                                     concerns.owned_rows(plan_map, "W2"), ["S1"], "W2", deferred=True)
        self.assertEqual(concerns.deferred_items(plan_map, ["W1", "W2"]), ["W2"])

    def test_vertical_slice_display_and_reflect_and_revise_enrichment_queue(self) -> None:
        with tempfile.TemporaryDirectory(prefix="shiploop-vertical-") as temp:
            repo = Path(temp).resolve() / "repo"
            repo.mkdir()
            run_dir = Path(temp).resolve() / "run"
            run_dir.mkdir()
            state = nav.new_state(str(repo), "Build full-stack app: spine first, then enrich.",
                                  improve_skill=str(CARD), planning_review="none")
            done = {"outcome": "done", "summary": "Synthetic."}
            # Walk to W1 step-plan with vertical W1 spine + W2 deferred enrich.
            while nav.current_stage(state) != "step-plan":
                stage, action = nav.current_stage(state), nav.current_action(state)["id"]
                extra = {}
                if stage == "plan":
                    extra = {
                        "work_items": [
                            {"id": "W1", "title": "Thin vertical spine", "slice": "spine", "context": "E2E smoke check."},
                            {"id": "W2", "title": "Enrich filters", "slice": "enrich", "context": "Deferred detail."},
                        ],
                        "concerns": {"W1": fx.no_concerns_map(["W1"])["W1"], "W2": "deferred"},
                    }
                state = nav.apply(state, action, {**done, **extra})
            sp_w1 = nav.render(None, run_dir, state)
            self.assertIn("Work item slice: spine", sp_w1)
            self.assertIn("Cut a larger item vertically (end-to-end slice first", sp_w1)
            self.assertNotIn("module or layer boundary", sp_w1)

            # Walk W1 to reflect-and-revise and check progressive enrichment wording + queue update to W2.
            while nav.current_stage(state) != "reflect-and-revise":
                stage, action = nav.current_stage(state), nav.current_action(state)["id"]
                extra = {"steps": [{"id": "S1", "task": "Build spine", "proof": "true"}]} if stage == "step-plan" else {}
                state = nav.apply(state, action, {**done, **extra})
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, action, {"summary": "Synthetic review."})
            rr_pkt = nav.render(None, run_dir, state)
            self.assertIn("progressive enrichment: when pending enrichment items (`W2+`) remain", rr_pkt)

            # Non-final reflect-and-revise queue edit starts mid-run Improve; move on to W2 step-plan without Improve,
            # then verify product-acceptance and release-verify surface the deferred-concerns checklist for W2.
            rr_action = nav.current_action(state)["id"]
            state = nav.apply(state, rr_action, {
                **done,
                "work_items": [{"id": "W2", "title": "Enrich filters", "slice": "enrich",
                                "context": "Carry W1 E2E smoke as regression baseline."}],
            })
            self.assertIsNotNone(state.get("active_improve"))
            state = nav.finish_improve(state, rr_action, {"summary": "Synthetic mid-run reflection review."})
            self.assertEqual((nav.current_stage(state), nav._current_work_item(state)), ("step-plan", "W2"))
            sp_w2 = nav.render(None, run_dir, state)
            self.assertIn("Work item slice: enrich", sp_w2)
            self.assertIn("deferred at plan (rolling-wave enrichment)", sp_w2)
            self.assertIn('[{"id": "<concern>", "steps": ["S1"]}]', sp_w2)
            self.assertIn(", ".join(concerns.CONCERN_IDS), sp_w2)
            self.assertIn("Carry W1 E2E smoke as regression baseline.", sp_w2)
            w2_sp_action = nav.current_action(state)["id"]
            state = nav.apply(state, w2_sp_action, {
                **done,
                "steps": [{"id": "S1", "task": "Enrich", "proof": "true"}],
                "concerns": [{"id": "ui", "steps": ["S1"]}],
            })
            self.assertIsNone(state.get("active_improve"), "deferred W2 step-plan must not start upfront Improve")
            while nav.current_stage(state) != "product-acceptance":
                st_name, act_id = nav.current_stage(state), nav.current_action(state)["id"]
                if st_name in ("implement", "test", "document"):
                    self.assertIn("Step-plan mapped concerns for W2: ui (S1).", nav.render(None, run_dir, state))
                extra = {"work_items": []} if st_name == "reflect-and-revise" else {}
                state = nav.apply(state, act_id, {**done, **extra})
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, act_id, {"summary": "Synthetic review."})
            pa_pkt = nav.render(None, run_dir, state)
            self.assertIn("Deferred concerns checklist (rolling-wave items without upfront plan maps: W2)", pa_pkt)
            self.assertIn("Step-plan mapped: W2 (ui).", pa_pkt)
            while nav.current_stage(state) != "release-verify":
                st_name, act_id = nav.current_stage(state), nav.current_action(state)["id"]
                state = nav.apply(state, act_id, dict(done))
                if state.get("active_improve") is not None:
                    state = nav.finish_improve(state, act_id, {"summary": "Synthetic review."})
            rv_pkt = nav.render(None, run_dir, state)
            self.assertIn("Deferred concerns checklist (rolling-wave items without upfront plan maps: W2)", rv_pkt)
            self.assertIn("Step-plan mapped: W2 (ui).", rv_pkt)

            # Post-plan items added via reflect-and-revise/add-work must also allow optional step-plan concerns.
            state_post_plan = {
                **state,
                "status": "active",
                "stage": "inner-loop",
                "action": None,
                "work_index": 2,
                "work_items": [
                    *state["work_items"],
                    {"id": "W3", "title": "Corrective follow-up", "slice": "corrective"},
                ],
                "inner_loops": {
                    **(state.get("inner_loops") or {}),
                    "W3": {"stage": "step-plan", "action": nav._new_action("step-plan")},
                },
            }
            sp_w3_pkt = nav.render(None, run_dir, state_post_plan)
            self.assertIn("post-plan item W3", sp_w3_pkt)
            self.assertIn('[{"id": "<concern>", "steps": ["S1"]}]', sp_w3_pkt)
            self.assertIn(", ".join(concerns.CONCERN_IDS), sp_w3_pkt)
            with self.assertRaisesRegex(nav.NavigatorError, f"the concerns are {', '.join(concerns.CONCERN_IDS)}"):
                nav._check_submitted_concerns(
                    state_post_plan,
                    "step-plan",
                    {"outcome": "done", "steps": [{"id": "S1"}], "concerns": [{"id": "bogus", "steps": ["S1"]}]},
                )
            nav._check_submitted_concerns(
                state_post_plan,
                "step-plan",
                {"outcome": "done", "steps": [{"id": "S1"}], "concerns": [{"id": "security", "steps": ["S1"]}]},
            )


class PlanningLoopStatusAndObservabilityTests(PlanningLoopCliBase):
    """Iterative plan-loop cadence, automatic draft snapshots, live progress/status/story/report, and redaction."""

    def test_snapshots_live_status_progress_story_and_report_across_iterations(self) -> None:
        repo = self.init_repo()
        run_dir = self.init_run(repo, planning_review="none")
        questions = [{
            "id": "Q1", "category": "K1", "question": "Does v1 cap batches at 25?",
            "changes": "Batch size or v2 fallback", "route": "experiment",
            "default": "Single batch", "blocks": "plan",
        }]
        state = self.saved(run_dir)
        intake_res = fx.fixture_intake(state, {"outcome": "done", "summary": "Mapped request."})
        intake_res["question_categories"] = [
            {"id": "K1", "applies": "yes"},
            *[{"id": f"K{n}", "applies": "no", "reason": "n/a"} for n in range(2, 13)],
        ]
        intake_res["questions"] = questions
        self.complete_stage(run_dir, intake_res)
        (repo / "docs" / "shiploop").mkdir(parents=True, exist_ok=True)
        (repo / "docs" / "shiploop" / "environment.md").write_text("# Env\n\n## Commands\n- true\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Discovered repo.", **fx.fixture_discovery()})
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Researched."})
        spec_path = repo / "docs" / "shiploop" / "spec.md"
        spec_path.write_text("# Spec\n\n## R-1\nExport records.\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Spec.", "primary": ["R-1"],
                                      "defaults": [], "evidence_refs": [str(spec_path)]})
        (repo / "docs" / "shiploop" / "architecture.md").write_text("# Arch\n\n## Decisions\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Strategy.", **fx.fixture_test_layers(),
                                      "evidence_refs": [str(repo / "docs" / "shiploop" / "environment.md")]})

        pkt = self.cli("next", "--run-dir", run_dir, "--full").stdout
        self.assertIn('exit_assessment: "unsatisfied"', pkt)

        state = self.saved(run_dir)
        action = nav.current_action(state)["id"]
        contract = run_dir / loops.contract_path(action)
        receipt = run_dir / loops.terminal_path(action)
        bound = loops.runtime(state)
        started = subprocess.run(
            [sys.executable, bound["runtime_cli"], "start", "--receipt", str(receipt), "--directory", str(receipt.parent)],
            input=contract.read_text(encoding="utf-8"), text=True, capture_output=True, check=True,
        )
        packet1 = json.loads(started.stdout)

        # Iteration 1: write provisional plan draft + sandbox experiment with api_key secret to test redaction.
        exp_dir = run_dir / "experiments" / "probe-v1"
        exp_dir.mkdir(parents=True, exist_ok=True)
        (exp_dir / "decision.md").write_text(
            "# Probe v1\nv1 failed above 25 records api_key=sk_secret_token_987654\n", encoding="utf-8"
        )
        (exp_dir / "meta.json").write_text(json.dumps({
            "question": "Q1", "hypothesis": "v1 fails >25", "outcome": "confirmed cap=25", "plan_changed": True,
        }), encoding="utf-8")
        action, draft = self.write_result(run_dir, {
            "outcome": "done", "headline": "Provisional plan.", "summary": "Draft 1.",
            "evidence_refs": [str(receipt), str(exp_dir / "decision.md")],
            "work_items": [{"id": "W1", "title": "Spine", "slice": "spine", "follows": ["R-1"]},
                           {"id": "W2", "title": "Enrich", "slice": "enrich", "follows": ["R-1"]}],
            "concerns": {"W1": fx.no_concerns_map(["W1"])["W1"], "W2": "deferred"},
            "assumptions": [{"id": "A1", "question": "Q1", "assumption": "v1 caps at 25",
                             "disposition": "probed", "check": "node probe.js",
                             "evidence": [str(exp_dir / "decision.md")], "effect": "Use 25-record chunks."}],
        })
        self.cli("check", "--run-dir", run_dir, "--action", action, "--result", draft)
        self.assertTrue((run_dir / "experiments" / "plan-iter-1.md").is_file())
        snap1_bytes = (run_dir / "experiments" / "plan-iter-1.md").read_text(encoding="utf-8")

        # Close iteration 1 as unsatisfied using real stdin JSON report so iteration 2 begins.
        iter1_done = subprocess.run(
            list(packet1["done_argv"]),
            input=json.dumps({
                "classification": "non-trivial", "exit_assessment": "unsatisfied",
                "continuation_assessment": "allowed",
                "evidence": f"Ran probe-v1 at {exp_dir}",
                "handoff": "Iteration 1 proved v1 cap=25; checking v2 next.",
            }),
            text=True, capture_output=True, check=True,
        )
        packet2 = json.loads(iter1_done.stdout)
        live_snap = progress_data.build_snapshot(run_dir)
        self.assertEqual(live_snap["planning"]["loop"]["action_number"], 2)
        self.assertEqual(live_snap["planning"]["loop"]["summary"], "Iteration 1 proved v1 cap=25; checking v2 next.")
        self.assertEqual(live_snap["planning"]["experiments"][0]["id"], "probe-v1")
        self.assertNotIn("sk_secret_token_987654", json.dumps(live_snap))
        status_text = self.cli("status", "--run-dir", str(run_dir)).stdout
        self.assertIn("Plan loop: iter 2 (active)", status_text)
        self.assertIn("probe-v1", status_text)
        self.assertNotIn(str(run_dir), status_text)
        live_html = progress_render.render(live_snap)
        self.assertIn("Planning &amp; experiments", live_html)
        self.assertIn("Until Loop iter 2 · active", live_html)
        self.assertIn("probe-v1", live_html)
        self.assertNotIn("sk_secret_token_987654", live_html)
        story_ev = next(e for e in live_snap["story"]["events"] if e.get("kind") == "until")
        self.assertEqual(story_ev.get("iteration"), 2)
        self.assertIn("iter 2 ·", story_ev["summary"])
        narr_md = narrative.markdown(nav.narrative_facts(self.saved(run_dir), None, root=run_dir))
        self.assertIn("Until Loop iter 2", narr_md)
        self.assertIn("1 sandbox", narr_md)

        # Iteration 2: revise plan draft and complete loop cleanly.
        action, draft = self.write_result(run_dir, {
            "outcome": "done", "headline": "Vertical plan after probe.", "summary": "Draft 2 with spine+enrich.",
            "evidence_refs": [str(receipt), str(exp_dir / "decision.md")],
            "work_items": [{"id": "W1", "title": "Spine", "slice": "spine", "follows": ["R-1"]},
                           {"id": "W2", "title": "Enrich", "slice": "enrich", "follows": ["R-1"]}],
            "concerns": {"W1": fx.no_concerns_map(["W1"])["W1"], "W2": "deferred"},
            "assumptions": [{"id": "A1", "question": "Q1", "assumption": "v1 caps at 25",
                             "disposition": "probed", "check": "node probe.js",
                             "evidence": [str(exp_dir / "decision.md")], "effect": "Use 25-record chunks."}],
        })
        subprocess.run(
            list(packet2["done_argv"]),
            input=json.dumps({
                "classification": "trivial", "exit_assessment": "satisfied",
                "continuation_assessment": "allowed",
                "evidence": "All checks passed cleanly.",
                "handoff": "Confirmed plan after iteration 2 check.",
            }),
            text=True, capture_output=True, check=True,
        )
        self.cli("complete", "--run-dir", run_dir, "--action", action, "--result", draft)

        self.assertEqual((run_dir / "experiments" / "plan-iter-1.md").read_text(encoding="utf-8"), snap1_bytes)
        self.assertTrue((run_dir / "experiments" / "plan-iter-2.md").is_file())
        self.assertIn("Draft 2 with spine+enrich.", (run_dir / "experiments" / "plan-iter-2.md").read_text(encoding="utf-8"))

        post_snap = progress_data.build_snapshot(run_dir)
        self.assertTrue(post_snap["plan_accepted"])
        self.assertEqual(post_snap["work_items"][0]["slice"], "spine")
        self.assertEqual(post_snap["work_items"][0]["concerns_mode"], "mapped")
        self.assertEqual(post_snap["work_items"][1]["slice"], "enrich")
        self.assertEqual(post_snap["work_items"][1]["concerns_mode"], "deferred")
        post_html = progress_render.render(post_snap)
        self.assertIn("pill-slice", post_html)
        self.assertIn("rolling-wave · concerns deferred", post_html)
        post_status = self.cli("status", "--run-dir", str(run_dir)).stdout
        self.assertIn("Plan:      2 loop iters · 1 experiment probed · slices spine->enrich", post_status)

        report_html = nav._render_report(self.saved(run_dir), run_dir)
        self.assertIn("<h2>Planning experiments &amp; slicing</h2>", report_html)
        self.assertIn("Plan Until Loop iterations: 2; sandboxes: 1; draft snapshots: 2; probed assumptions: 1.", report_html)
        self.assertIn("Use 25-record chunks.", report_html)

    def test_parked_plan_improve_surfaces_seed_result_slices_and_probed_assumptions(self) -> None:
        import shiploop_planning_status as planning_status

        state = {
            "status": "active",
            "stage": "plan",
            "action": {"id": "plan-seed", "stage": "plan"},
            "work_items": [{"id": "W1", "title": "Intake placeholder"}],
            "accepted": {
                "intake-1": {
                    "questions": [{"id": "Q1", "route": "experiment", "question": "Check payload limit?"}],
                },
            },
            "history": [{"stage": "intake", "action": "intake-1", "outcome": "done"}],
            "active_improve": {
                "stage": "plan",
                "action_id": "plan-seed",
                "seed_result": {
                    "work_items": [
                        {"id": "W1", "title": "Thin spine", "slice": "spine"},
                        {"id": "W2", "title": "Enrich filters", "slice": "enrich"},
                    ],
                    "concerns": {"W1": [{"id": "api", "applies": "no"}], "W2": "deferred"},
                    "assumptions": [{
                        "id": "A1", "disposition": "probed", "question": "Q1",
                        "assumption": "Q1 payload limit confirmed at 25",
                        "effect": "Batch writes in 25-record chunks",
                        "evidence": ["experiments/cap/decision.md"],
                    }],
                },
            },
        }
        obs = planning_status.plan_observability(None, state)
        self.assertFalse(obs["plan_accepted"])
        self.assertEqual(obs["assumptions_summary"]["probed"], 1)
        self.assertEqual(obs["probed_rows"][0]["statement"], "Q1 payload limit confirmed at 25")
        self.assertEqual(obs["experiment_questions"][0]["status"], "probed")
        self.assertEqual(obs["experiment_questions"][0]["assumption_id"], "A1")
        self.assertEqual(obs["work_items"], [
            {"id": "W1", "title": "Thin spine", "slice": "spine", "concerns_mode": "mapped"},
            {"id": "W2", "title": "Enrich filters", "slice": "enrich", "concerns_mode": "deferred"},
        ])

    def test_decision_md_without_meta_json_sets_question_probing_and_plan_changed(self) -> None:
        import shiploop_planning_status as planning_status

        repo = self.init_repo()
        run_dir = self.init_run(repo, prompt="Export CSV via tools/legacy-batch.js.", planning_review="none")
        state = self.saved(run_dir)
        intake_res = fx.fixture_intake(state, {"outcome": "done", "summary": "S1 routed to Q1."})
        intake_res["question_categories"] = [
            {"id": "K1", "applies": "yes"},
            *[{"id": f"K{n}", "applies": "no", "reason": "n/a"} for n in range(2, 13)],
        ]
        intake_res["questions"] = [{
            "id": "Q1", "category": "K3", "question": "Check batch cap?",
            "changes": "Batch strategy", "route": "experiment", "default": "20 rows", "blocks": "plan",
        }]
        self.complete_stage(run_dir, intake_res)
        (repo / "docs" / "shiploop").mkdir(parents=True, exist_ok=True)
        (repo / "docs" / "shiploop" / "environment.md").write_text("# Env\n\n## Commands\n- true\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Discovered.", **fx.fixture_discovery()})
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Researched."})
        spec_path = repo / "docs" / "shiploop" / "spec.md"
        spec_path.write_text("# Spec\n\n## R-1\nExport.\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Spec.", "primary": ["R-1"],
                                      "defaults": [], "evidence_refs": [str(spec_path)]})
        (repo / "docs" / "shiploop" / "architecture.md").write_text("# Arch\n\n## Decisions\n", encoding="utf-8")
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Strategy.", **fx.fixture_test_layers(),
                                      "evidence_refs": [str(repo / "docs" / "shiploop" / "environment.md")]})

        state = self.saved(run_dir)
        exp = run_dir / "experiments" / "batch-cap"
        exp.mkdir(parents=True, exist_ok=True)
        (exp / "decision.md").write_text("# Q1 batch limit probe\nPlan changed: yes\nMax 20 rows.\n", encoding="utf-8")

        obs = planning_status.plan_observability(run_dir, state)
        self.assertEqual(obs["experiments"][0]["question"], "Q1")
        self.assertIs(obs["experiments"][0]["plan_changed"], True)
        self.assertEqual(obs["experiment_questions"][0]["status"], "probing")

    def test_step_plan_progressive_discovery_loop_fast_path_probe_and_packet_surfacing(self) -> None:
        """step-plan supports zero-experiment pass-1 completion and multi-pass RUN/experiments/ probing, surfaces
        `follows`, due `A<n>` alert in packet_head, context-index slice/follows, and step-plan experiment origin."""
        import shiploop_planning_status as planning_status

        repo = self.init_repo()
        (repo / "src").mkdir(exist_ok=True)
        (repo / "src" / "clamp.py").write_text("def clamp(v, lo, hi):\n    return max(lo, min(hi, v))\n", encoding="utf-8")
        _git(repo, self.env, "add", "src/clamp.py")
        _git(repo, self.env, "-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "add clamp")

        run_dir = self.init_run(repo, planning_review="none")
        self.advance_to_plan(repo, run_dir)
        state = self.saved(run_dir)
        plan_action = state["action"]["id"]
        bound = loops.runtime(state)
        subprocess.run(
            [sys.executable, bound["runtime_cli"], "start",
             "--receipt", str(loops.receipt_path(run_dir, plan_action)),
             "--directory", str(run_dir / "loops")],
            input=(run_dir / loops.contract_path(plan_action)).read_text(encoding="utf-8"),
            text=True, capture_output=True, check=True,
        )
        # Complete plan with open A1 due at W1 and rolling-wave W2 deferred.
        receipt = loop_support.finish_loop(run_dir, note="done")
        self.complete_stage(run_dir, {
            "outcome": "done",
            "summary": "Planned W1 spine and W2 enrich.",
            "evidence_refs": [str(receipt)],
            "work_items": [
                {"id": "W1", "title": "Clamp spine", "slice": "spine", "follows": ["R-1", "AD-1"], "context": "Fix clamp."},
                {"id": "W2", "title": "Export enrich", "slice": "enrich", "follows": ["R-2"], "context": "Export rows."},
            ],
            "concerns": {"W1": fx.no_concerns_map(["W1"])["W1"], "W2": "deferred"},
            "assumptions": [{
                "id": "A1",
                "assumption": "src/clamp.py accepts floats cleanly",
                "disposition": "open",
                "due_item": "W1",
                "settle": "Run a python probe checking float bounds in RUN/experiments/",
                "reason": "Will test on prepared repo at step-plan.",
            }],
        })
        self.complete_stage(run_dir, {"outcome": "done", "summary": "Prepared.", "evidence_refs": [str(repo / "docs" / "shiploop" / "environment.md")]})

        state = self.saved(run_dir)
        self.assertEqual(nav.current_stage(state), "step-plan")
        sp_action = nav.current_action(state)["id"]

        # Packet head preserves Work item follows and P1 Open plan assumptions due alert even under a tight
        # budget where QUOTED blocks are dropped; context-index shows Slice & Follows.
        pkt_path = run_dir / "packets" / f"{sp_action}.md"
        self.cli("next", "--run-dir", run_dir)
        head_only = nav.packet_head(None, run_dir, self.saved(run_dir), pkt_path)
        self.assertIn("Work item follows: R-1, AD-1", head_only)
        self.assertIn("Open plan assumptions due at W1: A1", head_only)
        self.assertNotIn("QUOTED_ASSUMPTION_TAIL", head_only)  # sanity check
        # Force a tight budget below whole packet size so QUOTED is dropped while P1 test-evidence stays in head.
        tight_head = nav.packet_head(
            None, run_dir, self.saved(run_dir), pkt_path,
            measure=lambda s: int(len(s) * 1.45) if len(s) > 22_000 else len(s),
        )
        self.assertIn("Work item follows: R-1, AD-1", tight_head)
        self.assertIn("Open plan assumptions due at W1: A1", tight_head)
        self.assertNotIn("A1 (consumer: step-plan W1; settle:", tight_head)
        idx_text = (run_dir / "context-index.md").read_text(encoding="utf-8")
        self.assertIn("- Slice: spine", idx_text)
        self.assertIn("- Follows: R-1, AD-1", idx_text)

        # Pass 1: run an isolated step-plan probe under RUN/experiments/clamp-probe/ with explicit Assumption header
        # after mentioning another ID in prose; planning_status must prioritize header + partition origin cleanly.
        exp_dir = run_dir / "experiments" / "clamp-probe"
        exp_dir.mkdir(parents=True, exist_ok=True)
        out_file = exp_dir / "out.txt"
        out_file.write_text("clamp(1.5, 0.0, 1.0) == 1.0\n", encoding="utf-8")
        (exp_dir / "decision.md").write_text(
            "Stage: step-plan\nAssumption: A1\nPlan changed: yes\nFollow-on note (not Q9): A1 confirmed for floats.\n",
            encoding="utf-8",
        )
        obs = planning_status.plan_observability(run_dir, self.saved(run_dir))
        self.assertEqual(obs["experiments"][0]["origin"], "step-plan")
        self.assertEqual(obs["experiments"][0]["question"], "A1")
        status_text = "\n".join(planning_status.status_lines(obs))
        self.assertIn("1 inner probe", status_text)
        self.assertNotIn("1 experiment probed", status_text)

        sp_contract = run_dir / loops.contract_path(sp_action)
        sp_receipt = loops.receipt_path(run_dir, sp_action)
        p1 = json.loads(subprocess.run(
            [sys.executable, bound["runtime_cli"], "start", "--receipt", str(sp_receipt), "--directory", str(sp_receipt.parent)],
            input=sp_contract.read_text(encoding="utf-8"), text=True, capture_output=True, check=True,
        ).stdout)
        p2 = json.loads(subprocess.run(
            list(p1["done_argv"]),
            input=json.dumps({
                "classification": "non-trivial", "exit_assessment": "unsatisfied",
                "continuation_assessment": "allowed",
                "evidence": f"Ran clamp probe saved at {out_file}.",
                "handoff": "Draft step-plan with A1 settled and run shiploop check.",
            }),
            text=True, capture_output=True, check=True,
        ).stdout)
        self.assertEqual(p2["status"], "active")
        self.assertEqual(p2["progress"]["action_number"], 2)

        arch_file = repo / "docs" / "shiploop" / "architecture.md"
        arch_file.write_text(
            arch_file.read_text(encoding="utf-8") + "\n### AD-2\nClamp accepts finite floats cleanly.\n",
            encoding="utf-8",
        )
        sp_result = {
            "outcome": "done",
            "summary": "Planned S1 after isolated probe confirmed float clamp behavior.",
            "evidence_refs": [str(sp_receipt), str(out_file), str(arch_file)],
            "follows": ["R-1", "AD-1", "AD-2"],
            "paths": ["src/clamp.py"],
            "criteria": [
                {
                    "id": "C1",
                    "text": "clamp handles float bounds for R-1. Confirm by: running python3 -m unittest; pass when TC-1 exits 0.",
                    "confirm": "executed",
                    "from": "A1",
                },
            ],
            "steps": [{
                "id": "S1",
                "task": "Verify float bounds for C1 following R-1, AD-1 and AD-2.",
                "deps": [],
                "criteria": ["C1"],
                "paths": ["src/clamp.py"],
                "proof": "python3 -c 'import sys; sys.path.insert(0, \"src\"); from clamp import clamp; assert clamp(1.5, 0.0, 1.0) == 1.0'",
                "skills": [],
            }],
            "expectations": [{
                "id": "E1",
                "state": "works",
                "statement": "src/clamp.py exists and loads.",
                "steps": ["S1"],
                "paths": ["src/clamp.py"],
                "check": "test -f src/clamp.py",
            }],
            "test_commands": [
                {"command": "python3 -m unittest -v", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]},
            ],
            "check_na": "No configured linter in fixture.",
            "minimum_na": "Single step covers full regression scope.",
        }
        _, sp_path = self.write_result(run_dir, sp_result)
        checked = self.cli("check", "--run-dir", run_dir, "--action", sp_action, "--result", sp_path)
        self.assertIn("the check says yes for step-plan", checked.stdout)
        term = json.loads(subprocess.run(
            list(p2["done_argv"]),
            input=json.dumps({
                "classification": "non-trivial", "exit_assessment": "satisfied",
                "continuation_assessment": "allowed",
                "evidence": f"shiploop check passed after probe {out_file}.",
                "handoff": "Ready for step-plan complete.",
            }),
            text=True, capture_output=True, check=True,
        ).stdout)
        self.assertEqual(term["status"], "complete")
        self.cli("complete", "--run-dir", run_dir, "--action", sp_action, "--result", sp_path)
        self.assertEqual(nav.current_stage(self.saved(run_dir)), "test-spec")

        # Downstream inner stage and context-index reflect the AD-2 follows updated at step-plan.
        ts_pkt = self.cli("next", "--run-dir", run_dir, "--full").stdout
        self.assertIn("Work item follows: R-1, AD-1, AD-2", ts_pkt)
        self.assertIn("- Follows: R-1, AD-1, AD-2", (run_dir / "context-index.md").read_text(encoding="utf-8"))

        # Zero-experiment 1-pass fast path at step-plan also satisfies the loop gate cleanly.
        fast_repo = self.init_repo(name="repo-fast")
        (fast_repo / "src").mkdir(exist_ok=True)
        (fast_repo / "src" / "clamp.py").write_text("def clamp(v, lo, hi):\n    return max(lo, min(hi, v))\n", encoding="utf-8")
        _git(fast_repo, self.env, "add", "src/clamp.py")
        _git(fast_repo, self.env, "-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "add clamp")
        fast_run_dir = self.init_run(fast_repo, name="run-fast", planning_review="none")
        self.advance_to_plan(fast_repo, fast_run_dir)
        fstate = self.saved(fast_run_dir)
        fp_act = fstate["action"]["id"]
        subprocess.run(
            [sys.executable, bound["runtime_cli"], "start",
             "--receipt", str(loops.receipt_path(fast_run_dir, fp_act)),
             "--directory", str(fast_run_dir / "loops")],
            input=(fast_run_dir / loops.contract_path(fp_act)).read_text(encoding="utf-8"),
            text=True, capture_output=True, check=True,
        )
        frec = loop_support.finish_loop(fast_run_dir, note="no plan experiments")
        self.complete_stage(fast_run_dir, {
            "outcome": "done", "summary": "Single cohesive high-confidence item.",
            "evidence_refs": [str(frec)],
            "work_items": [{"id": "W1", "title": "Clamp fix", "slice": "spine", "follows": ["R-1", "R-2", "AD-1"], "context": "Simple."}],
            "concerns": fx.no_concerns_map(["W1"]), "assumptions": [],
        })
        self.complete_stage(fast_run_dir, {"outcome": "done", "summary": "Prepared.", "evidence_refs": [str(fast_repo / "docs" / "shiploop" / "environment.md")]})
        fsp_act = nav.current_action(self.saved(fast_run_dir))["id"]
        self.cli("next", "--run-dir", fast_run_dir)
        f_p1 = json.loads(subprocess.run(
            [sys.executable, bound["runtime_cli"], "start",
             "--receipt", str(loops.receipt_path(fast_run_dir, fsp_act)),
             "--directory", str(fast_run_dir / "loops")],
            input=(fast_run_dir / loops.contract_path(fsp_act)).read_text(encoding="utf-8"),
            text=True, capture_output=True, check=True,
        ).stdout)
        f_res = dict(sp_result, follows=["R-1", "R-2", "AD-1"], evidence_refs=[str(loops.receipt_path(fast_run_dir, fsp_act))],
                     criteria=[{"id": "C1", "text": "clamp returns bounds for R-1. Confirm by: python3 -m unittest; pass when TC-1 exits 0.", "confirm": "executed"}])
        _, fsp_path = self.write_result(fast_run_dir, f_res)
        self.assertIn("the check says yes for step-plan", self.cli("check", "--run-dir", fast_run_dir, "--action", fsp_act, "--result", fsp_path).stdout)
        fterm = json.loads(subprocess.run(
            list(f_p1["done_argv"]),
            input=json.dumps({
                "classification": "trivial", "exit_assessment": "satisfied",
                "continuation_assessment": "allowed",
                "evidence": "High-confidence item planned directly with zero experiments.",
                "handoff": "Ready on iteration 1.",
            }),
            text=True, capture_output=True, check=True,
        ).stdout)
        self.assertEqual((fterm["status"], fterm["progress"]["action_number"]), ("complete", 1))
        self.cli("complete", "--run-dir", fast_run_dir, "--action", fsp_act, "--result", fsp_path)
        self.assertEqual(nav.current_stage(self.saved(fast_run_dir)), "test-spec")

    def test_story_keeps_step_plan_experiments_past_four_plan_sandboxes_and_scopes_to_owning_item(self) -> None:
        """shiploop_story filters experiments by origin before slicing [:4] and attributes step-plan probes to the
        owning work item's step-plan visit rather than cross-attaching across W1 and W2."""
        import shiploop_story as story

        repo = self.init_repo(name="repo-story")
        run_dir = self.init_run(repo, name="run-story", planning_review="none")
        for idx in range(1, 6):
            pdir = run_dir / "experiments" / f"0{idx}-plan-q{idx}"
            pdir.mkdir(parents=True, exist_ok=True)
            (pdir / "decision.md").write_text(f"Stage: plan\nQuestion: Q{idx}\nPlan probe {idx}.\n", encoding="utf-8")
        sp_dir = run_dir / "experiments" / "99-w2-seam"
        sp_dir.mkdir(parents=True, exist_ok=True)
        sp_dec = sp_dir / "decision.md"
        sp_dec.write_text("Stage: step-plan\nAssumption: A2\nProbed W2 batch cap.\n", encoding="utf-8")

        state = dict(self.saved(run_dir))
        state["history"] = [
            {"action": "a-plan", "stage": "plan", "workitem": None, "outcome": "done"},
            {"action": "a-sp-w1", "stage": "step-plan", "workitem": "W1", "outcome": "done"},
            {"action": "a-sp-w2", "stage": "step-plan", "workitem": "W2", "outcome": "done"},
        ]
        state["accepted"] = {
            "a-plan": {"outcome": "done", "summary": "Planned W1 and W2.", "evidence_refs": []},
            "a-sp-w1": {"outcome": "done", "summary": "High-confidence W1.", "evidence_refs": ["docs/shiploop/spec.md"]},
            "a-sp-w2": {"outcome": "done", "summary": "Probed W2 seam.", "evidence_refs": [str(sp_dec)]},
        }
        built, _ = story.build(run_dir, state, {"started": "2026-11-28T00:00:00Z", "entered": {}, "accepted": {}})
        ev_by_id = {row["id"]: row for row in built["evidence"]}
        visits_by_action = {v["action"]: v for v in built["visits"]}

        plan_rels = [ev_by_id[eid]["relative_path"] for eid in visits_by_action["a-plan"]["evidence"] if eid in ev_by_id]
        w1_rels = [ev_by_id[eid]["relative_path"] for eid in visits_by_action["a-sp-w1"]["evidence"] if eid in ev_by_id]
        w2_rels = [ev_by_id[eid]["relative_path"] for eid in visits_by_action["a-sp-w2"]["evidence"] if eid in ev_by_id]

        self.assertEqual(len(plan_rels), 4)
        self.assertTrue(all("plan-q" in r for r in plan_rels))
        self.assertNotIn("experiments/99-w2-seam/decision.md", w1_rels)
        self.assertIn("experiments/99-w2-seam/decision.md", w2_rels)

    def test_case_insensitive_experiment_origin_and_metrics_meta_parity(self) -> None:
        """Mixed-case Stage/Origin headers normalize in planning_status, and e2e metrics honors meta.json stage/origin."""
        import shiploop_planning_status as planning_status

        e2e_dir = str(ROOT / "test" / "shiploop_e2e")
        added = e2e_dir not in sys.path
        if added:
            sys.path.insert(0, e2e_dir)
        try:
            import metrics as e2e_metrics
        finally:
            if added and e2e_dir in sys.path:
                sys.path.remove(e2e_dir)

        repo = self.init_repo(name="repo-origin-norm")
        run_dir = self.init_run(repo, name="run-origin-norm", planning_review="none")

        d_sp_dec = run_dir / "experiments" / "01-sp-dec"
        d_sp_dec.mkdir(parents=True, exist_ok=True)
        (d_sp_dec / "decision.md").write_text("Stage: Step-Plan\nProbed seam.\n", encoding="utf-8")

        d_sp_meta = run_dir / "experiments" / "02-sp-meta"
        d_sp_meta.mkdir(parents=True, exist_ok=True)
        (d_sp_meta / "meta.json").write_text(json.dumps({"stage": "Step-Plan", "finding": "ok"}), encoding="utf-8")

        d_plan = run_dir / "experiments" / "03-plan-meta"
        d_plan.mkdir(parents=True, exist_ok=True)
        (d_plan / "meta.json").write_text(json.dumps({"origin": "PLAN", "hypothesis": "check"}), encoding="utf-8")

        exps, _ = planning_status.scan_experiments(run_dir, dict(self.saved(run_dir)))
        origins = {row["id"]: row["origin"] for row in exps}
        self.assertEqual(origins["01-sp-dec"], "step-plan")
        self.assertEqual(origins["02-sp-meta"], "step-plan")
        self.assertEqual(origins["03-plan-meta"], "plan")

        obs = e2e_metrics.planning_observability(run_dir, dict(self.saved(run_dir)))
        self.assertEqual(obs["plan_experiment_dirs"], 1)


if __name__ == "__main__":
    unittest.main()
