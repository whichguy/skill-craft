"""No-model campaign of one qualified cycle (cycle.py): a real worktree, ledger and epoch; the improver, the purpose
review, the decision and the cards stand in for the model and the runs."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import state_home

state_home.isolate()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test" / "shiploop_e2e"))
import boundary
import cycle
import epoch
import iterate
import judge
import learning_records as lr
import prediction as predictions
import purpose_check
import review as reviewer
import run as runner
import spread

CASES = ("hello", "csv-report")
JOURNAL = cycle.JOURNAL  # in the temporary worktree; this suite never reads the checked-in journal


def card(case, tokens=1_000_000, ok=True):
    return {"case": case, "floors": {"accuracy": "pass" if ok else "fail", "fidelity": "pass"},
            "validity": {"correctness": {"valid": True}, "attribution": {"valid": True}, "timing": {"valid": False}},
            "efficiency": {"tokens": tokens, "turns": 200, "totals_lower_bound": False}}


class CycleTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.worktree = self.temp / "worktree"
        self.worktree.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")
        self.write("skills/shiploop/scripts/x.py", "x = 1\n")
        self.write(JOURNAL, "# Learnings\n")
        self.ledger = self.worktree / "test" / "shiploop_e2e" / lr.LEDGER.name
        self.record = lr.new_id()
        lr.append("opened", self.record, self.ledger, title="the packet says how to proceed unattended",
                  anchor={"clause_id": "S-14", "relationship": "supports"}, materiality="material", confidence="high",
                  target="shiploop", files=["skills/shiploop/scripts/x.py"], proposal="say so")
        lr.append("admitted", self.record, self.ledger)
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        self.tip = self.git("rev-parse", "HEAD")
        catalog = json.loads((ROOT / "test" / "shiploop_e2e" / "cases.json").read_text())
        self.calibration = {"attempts": 1, "tolerance": 0.10, "metric": "tokens",
                            "sha256": spread.scoring_digest({c: catalog[c] for c in CASES})["sha256"]}
        self.args = argparse.Namespace(case="hello", generality_case="csv-report", host=None, model=None, effort=None,
                                       parallel=2, skip_reviews=True, budget=None, codex_bin="codex")
        self.prediction = {"contract": "prediction/1", "record": self.record, "anchor": "S-14",
                           "because": "a stated default replaces the pause, so fewer turns are spent waiting",
                           "effects": [{"case": "hello", "measure": "tokens", "direction": "down", "at_least": 0.15}],
                           "guards": [{"case": "*", "measure": "accuracy", "direction": "not_down"}]}

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.worktree), *args], check=True, capture_output=True,
                              text=True).stdout.strip()

    def write(self, path, text):
        target = self.worktree / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def improver(self, line="x = 2  # an unattended run records the default and proceeds\n", prediction=None, record=None):
        record = record or self.record
        prediction = prediction if prediction is not None else {**self.prediction, "record": record}

        def improve(worktree, findings, stage, args, prompt=None):
            self.assertIn(f"Learning-Record: {record}", prompt)
            self.assertIn('"prediction"', prompt)
            before = self.git("status", "--porcelain").splitlines()
            stage.mkdir()
            self.write("skills/shiploop/scripts/x.py", line)
            self.git("add", "skills/shiploop/scripts/x.py")
            self.git("commit", "-qm", f"candidate proposal: record the unattended default\n\nLearning-Record: {record}")
            return {"process": {"status": "exited"}, "report": {"prediction": prediction},
                    "base": self.git("rev-parse", "HEAD~1"),
                    "commits": [self.git("rev-parse", "HEAD")], "changed": ["skills/shiploop/scripts/x.py"],
                    "out_of_scope": [], "uncommitted": before, "withheld": [], "held_out_named": 0,
                    "grading": {"changed": []}}
        return improve

    def build(self, worktree, out):
        plugin = out / "plugins" / "shiploop"
        (plugin / "skills" / "shiploop").mkdir(parents=True)
        (plugin / "skills" / "shiploop" / "SKILL.md").write_text("built from " + self.git("rev-parse", "HEAD"))
        return plugin

    def scheduler_epoch(self, name, cases):
        plugin = self.temp / f"{name}-plugin"
        (plugin / "skills" / "shiploop").mkdir(parents=True)
        (plugin / "skills" / "shiploop" / "SKILL.md").write_text("scheduler fixture")
        driver = {"host": "codex", "model": "test-model", "effort": "high"}
        build = runner.tree_digest(plugin)
        registration = {
            "contract": "promotion/5", "purpose": "calibration",
            "cases": {case: {"role": "regression", "attempts": count} for case, count in cases.items()},
            "arms": {arm: {"shiploop_build": build, "driver": driver} for arm in ("control", "candidate")},
            "attempts": [{"id": f"{arm}-{case}-{number}", "arm": arm, "case": case}
                         for case, count in cases.items() for arm in ("control", "candidate")
                         for number in range(1, count + 1)],
            "qualification": boundary.qualification_snapshot(ROOT / "test" / "shiploop_e2e", list(cases)),
        }
        template = self.temp / f"{name}-registration.json"
        template.write_text(json.dumps(registration))
        root = self.temp / f"{name}-epoch"
        epoch.initialise(root, template)
        return root, {"control": plugin, "candidate": plugin}

    def run_scheduler(self, root, plugins, cleanup_by_case=None):
        spawned, started, finished, violations = [], [], set(), []
        active, previous = {}, {}
        ports_active, live = {}, []
        self.overlaps = []  # (case, cases already running) for each attempt that started
        cleanup_by_case = cleanup_by_case or {}

        class Child:
            def __init__(child, argv, **_kwargs):
                child.attempt_id = argv[argv.index("--attempt") + 1]
                child.output = None
                child.returncode = None
                child.polls = 0
                row = next(item for item in epoch.registration(root)["attempts"]
                           if item["id"] == child.attempt_id)
                child.case = row["case"]
                platform = runner.case_platform(child.case)
                child.target = (platform.get("kind"), platform.get("org")) if platform else None
                child.ports = set(runner.case_quality(child.case).get("refuse_ports") or [])
                spawned.append(child.attempt_id)
                taken = sorted(port for port in child.ports if port in ports_active)
                if taken:  # run.py leases a declared fixed port machine-wide: a second attempt on it would be refused
                    violations.append(f"{child.attempt_id} spawned while {ports_active[taken[0]]} held port {taken[0]}")
                    child.returncode = 1
                    return
                if child.target is not None:
                    if child.target in active:
                        violations.append(f"{child.attempt_id} spawned while {active[child.target]} was running")
                        child.returncode = 1
                        return
                    prior = previous.get(child.target)
                    if prior is not None:
                        try:
                            output, _receipt = epoch.sealed_run(root, prior)
                            cleanup = (json.loads((output / "result.json").read_text()).get("platform") or {}).get("cleanup")
                        except (OSError, ValueError):
                            cleanup = None
                        if (prior not in finished or not isinstance(cleanup, dict) or cleanup.get("ran") is not True
                                or cleanup.get("ok") is not True or cleanup.get("kept") is True):
                            violations.append(f"{child.attempt_id} started before {prior} had a sealed clean receipt")
                            child.returncode = 1
                            return
                    active[child.target] = child.attempt_id
                intent = epoch.launch_intent(root, child.attempt_id, plugins[row["arm"]])
                child.output = Path(intent["output"])
                started.append(child.attempt_id)
                for port in child.ports:
                    ports_active[port] = child.attempt_id
                self.overlaps.append((child.case, [other.case for other in live]))
                live.append(child)

            def poll(child):
                if child.returncode is not None:
                    return child.returncode
                child.polls += 1
                if child.polls < 2:
                    return None
                child.output.mkdir()
                result = {"case": child.case, "pass": child.target is None}
                if child.target is not None:
                    cleanup = cleanup_by_case.get(child.case, {"ran": True, "ok": True})
                    if cleanup is not None:
                        result["platform"] = {"cleanup": cleanup}
                        platform_dir = child.output / "platform"
                        platform_dir.mkdir()
                        (platform_dir / "cleanup-record.json").write_text(json.dumps(cleanup))
                (child.output / "result.json").write_text(json.dumps(result))
                epoch.record_run(root, child.attempt_id)
                finished.add(child.attempt_id)
                if child.target is not None:
                    active.pop(child.target, None)
                    previous[child.target] = child.attempt_id
                for port in child.ports:
                    ports_active.pop(port, None)
                live.remove(child)
                child.returncode = 0
                return child.returncode

        ticks = 0
        def fast_sleep(_seconds):
            nonlocal ticks
            ticks += 1
            if ticks > 200:
                raise AssertionError("launch_all did not stop with only blocked targets pending")

        with mock.patch.object(cycle.subprocess, "Popen", side_effect=Child), \
                mock.patch.object(cycle.time, "sleep", side_effect=fast_sleep):
            cycle.launch_all(root, plugins, parallel=2, logs=root.parent / f"{root.name}-logs")
        return spawned, started, violations

    def launch_all(self, root, plugins, parallel, logs):
        for row in epoch.state(root)["attempts"]:
            intent = epoch.launch_intent(root, row["id"], plugins[row["arm"]])
            output = Path(intent["output"])
            output.mkdir()
            (output / "result.json").write_text(json.dumps({"case": row["case"], "pass": True}))
            epoch.record_run(root, row["id"])
        return []

    def run_cycle(self, decision="DROP", candidate_tokens=1_200_000, review=None, improver=None, launch=None,
                  builder=None, calibration=None, quick_ok=True):
        def cards(root):
            return (epoch.registration(root), json.loads((root / "prediction.json").read_text()),
                    [card("hello"), card("csv-report")], [card("hello", candidate_tokens), card("csv-report")])
        review = review or mock.Mock(return_value={"validity": {"status": "valid"}, "verdict": "aligned", "summary": "ok",
                                                  "prediction_follows": True})
        with mock.patch.object(iterate, "improve", side_effect=improver or self.improver()), \
                mock.patch.object(iterate, "quick_suite", return_value=quick_ok), \
                mock.patch.object(purpose_check, "review", review), \
                mock.patch.object(cycle, "build", side_effect=builder or self.build), \
                mock.patch.object(cycle, "launch_all", side_effect=launch or self.launch_all), \
                mock.patch.object(epoch, "decide", return_value={"decision": decision, "reasons": ["a stated reason"]}), \
                mock.patch.object(cycle.predictions, "_epoch_cards", side_effect=cards):
            result = cycle.qualify(self.worktree, "loop-test", self.record, self.temp / "out" / "cycle-1", self.args,
                                   calibration or self.calibration)
        return result, review

    def identical_build(self, worktree, out):
        plugin = self.temp / "identical-plugin"
        skill = plugin / "skills" / "shiploop"
        skill.mkdir(parents=True, exist_ok=True)
        (skill / "SKILL.md").write_text("same control and candidate build")
        return plugin

    def assert_early_learning(self, result, decision, record=None):
        record = record or self.record
        self.assertEqual(result["decision"], decision)
        self.assertEqual(self.git("status", "--porcelain"), "")
        message = self.git("log", "-1", "--format=%B")
        self.assertIn(record, message)
        self.assertIn(decision, message)
        lowered = message.lower()
        self.assertTrue(any(marker in lowered for marker in
                            ("unmeasured", "unknown measurement", "measurement unknown", "measurement: unknown")),
                        message)
        events = [row["event"] for row in lr.rows(self.ledger) if row["record"] == record]
        self.assertIn("rejected_at_purpose", events)

    def test_a_drop_keeps_the_candidate_as_a_ref_and_the_records_survive_the_reset(self):
        result, _ = self.run_cycle("DROP", 1_200_000)
        self.assertEqual(result["decision"], "DROP")
        self.assertEqual(self.git("rev-parse", "HEAD~1"), self.tip)
        candidate = self.git("rev-parse", f"refs/shiploop-loop/loop-test/{self.record}")
        self.assertNotEqual(candidate, self.tip)
        self.assertEqual((self.worktree / "skills/shiploop/scripts/x.py").read_text(), "x = 1\n")
        self.assertEqual(self.git("status", "--porcelain"), "")
        state = lr.current(self.ledger)[self.record]
        self.assertEqual((state["status"], state["decision"], state["verdict"]), ("refuted", "DROP", "refuted"))
        events = [row["event"] for row in lr.rows(self.ledger) if row["record"] == self.record]
        self.assertEqual(events[-3:], ["predicted", "decided", "verdict"])
        journal = (self.worktree / JOURNAL).read_text()
        self.assertIn(f"## Qualified cycle: {self.record}", journal)
        self.assertIn("kept as refs/shiploop-loop/loop-test/", journal)
        self.assertIn("| hello | tokens |", journal)
        message = self.git("log", "-1", "--format=%B")
        self.assertIn(self.tip, message)
        self.assertIn(candidate, message)
        self.assertIn(f"Learning-Record: {self.record}", message)
        self.assertIn(f"Candidate diff stat (`{self.tip}..{candidate}`)", message)
        self.assertIn("skills/shiploop/scripts/x.py", message)
        self.assertIn("UNADOPTED PROPOSAL", message.upper())
        self.assertIn("Decision DROP:", message)

    def test_a_promote_with_its_effect_observed_verifies_the_record_and_advances_the_tip(self):
        result, _ = self.run_cycle("PROMOTE", 800_000)
        self.assertEqual((result["decision"], result["verdict"]["verdict"]), ("PROMOTE", "confirmed"))
        message = self.git("log", "-1", "--format=%B")
        self.assertIn("Promoted candidate source — disposition: PROMOTE", message)
        self.assertNotIn("UNADOPTED PROPOSAL", message)
        self.assertNotEqual(self.git("rev-parse", "HEAD~1"), self.tip)
        self.assertEqual(self.git("rev-parse", "HEAD~2"), self.tip)
        self.assertEqual(lr.current(self.ledger)[self.record]["status"], "verified")

    def test_a_promote_the_prediction_does_not_explain_leaves_the_record_open(self):
        self.run_cycle("PROMOTE", 990_000)
        self.assertEqual(lr.current(self.ledger)[self.record]["status"], "unexplained_gain")

    def test_registration_binds_the_prediction_and_the_calibrated_attempts(self):
        self.run_cycle("DROP")
        root = self.temp / "out" / "cycle-1" / "epoch"
        registered = epoch.events(root)[0]
        self.assertIn("prediction_sha256", registered)
        reg = json.loads((root / "registration.json").read_text())
        self.assertEqual(reg["cases"], {"hello": {"role": "regression", "attempts": 1},
                                        "csv-report": {"role": "regression", "attempts": 1}})
        self.assertEqual((reg["efficiency"], reg["tolerance"], reg["purpose"]), (["tokens"], 0.10, "product_change"))

    def test_a_misaligned_purpose_rejects_before_any_run(self):
        review = mock.Mock(return_value={"validity": {"status": "valid"}, "verdict": "misaligned", "summary": "a rename"})
        result, _ = self.run_cycle(review=review)
        self.assert_early_learning(result, "REJECTED_AT_PURPOSE")
        self.assertFalse((self.temp / "out" / "cycle-1" / "epoch").exists())
        self.assertEqual(self.git("rev-parse", "HEAD^1"), self.tip)
        self.assertEqual(self.git("show", "HEAD:skills/shiploop/scripts/x.py"), "x = 1")
        message = self.git("log", "-1", "--format=%B")
        self.assertIn("UNADOPTED PROPOSAL", message.upper())
        self.assertIn("Decision REJECTED_AT_PURPOSE:", message)
        self.assertEqual(lr.current(self.ledger)[self.record]["status"], "deferred")

    def test_an_improver_with_no_candidate_commits_the_rejection_and_unknown_measurement(self):
        def no_candidate(worktree, findings, stage, args, prompt=None):
            return {"process": {"status": "exited"}, "report": {}, "base": self.git("rev-parse", "HEAD"),
                    "commits": [], "changed": [], "out_of_scope": [],
                    "uncommitted": self.git("status", "--porcelain").splitlines(), "withheld": [],
                    "held_out_named": 0, "grading": {"changed": []}}

        result, _ = self.run_cycle(improver=no_candidate)
        self.assert_early_learning(result, "NO_CANDIDATE")

    def test_an_unusable_committed_candidate_keeps_its_identity_without_adopting_its_source(self):
        candidate = []
        improve = self.improver()

        def out_of_scope(worktree, findings, stage, args, prompt=None):
            change = improve(worktree, findings, stage, args, prompt)
            candidate.append(change["commits"][-1])
            change["out_of_scope"] = ["another file"]
            return change

        result, _ = self.run_cycle(improver=out_of_scope)
        self.assert_early_learning(result, "NO_CANDIDATE")
        message = self.git("log", "-1", "--format=%B")
        self.assertIn(candidate[0], message)
        self.assertIn("Improve artifacts remain at", message)
        self.assertNotIn("Candidate source (full commit message", message)
        self.assertNotIn("Candidate diff stat", message)
        self.assertEqual(self.git("rev-parse", "HEAD^1"), self.tip)
        self.assertEqual(self.git("show", "HEAD:skills/shiploop/scripts/x.py"), "x = 1")

    def test_an_unusable_prediction_commits_the_rejection_and_unknown_measurement(self):
        invalid_prediction = {**self.prediction,
                              "effects": [{**self.prediction["effects"][0], "measure": "not-registered"}]}
        result, _ = self.run_cycle(improver=self.improver(prediction=invalid_prediction))
        self.assert_early_learning(result, "NO_PREDICTION")

    def test_a_refused_registration_commits_the_rejection_and_unknown_measurement(self):
        result, _ = self.run_cycle(builder=self.identical_build)
        self.assert_early_learning(result, "REFUSED")

    def test_a_rejected_cycle_cannot_make_the_next_candidate_look_uncommitted(self):
        next_record = lr.new_id()
        lr.append("opened", next_record, self.ledger, title="the other admitted lesson",
                  anchor={"clause_id": "S-14", "relationship": "supports"}, materiality="material",
                  confidence="high", target="shiploop", files=["skills/shiploop/scripts/x.py"], proposal="say so")
        lr.append("admitted", next_record, self.ledger)
        self.git("add", f"test/shiploop_e2e/{lr.LEDGER.name}")
        self.git("commit", "-qm", "seed second admitted record")
        self.tip = self.git("rev-parse", "HEAD")

        def no_candidate(worktree, findings, stage, args, prompt=None):
            return {"process": {"status": "exited"}, "report": {}, "base": self.git("rev-parse", "HEAD"),
                    "commits": [], "changed": [], "out_of_scope": [],
                    "uncommitted": self.git("status", "--porcelain").splitlines(), "withheld": [],
                    "held_out_named": 0, "grading": {"changed": []}}

        first, _ = self.run_cycle(improver=no_candidate)
        self.assertEqual(first["decision"], "NO_CANDIDATE")
        second_args = argparse.Namespace(**vars(self.args))
        with mock.patch.object(iterate, "improve", side_effect=self.improver(record=next_record)), \
                mock.patch.object(iterate, "quick_suite", return_value=True), \
                mock.patch.object(purpose_check, "review", mock.Mock(return_value={
                    "validity": {"status": "valid"}, "verdict": "aligned", "summary": "ok",
                                                  "prediction_follows": True})), \
                mock.patch.object(cycle, "build", side_effect=self.identical_build):
            second = cycle.qualify(self.worktree, "loop-test", next_record, self.temp / "out" / "cycle-2",
                                   second_args, self.calibration)

        self.assertNotEqual(second["decision"], "NO_CANDIDATE",
                            "the previous cycle's rejected ledger append looked like improver work")
        self.assert_early_learning(second, "REFUSED", next_record)
        events = {(row["record"], row["event"]) for row in lr.rows(self.ledger)}
        self.assertIn((self.record, "rejected_at_purpose"), events)
        self.assertIn((next_record, "rejected_at_purpose"), events)

    def test_an_unexpected_launch_exception_preserves_prediction_and_does_not_poison_the_next_record(self):
        next_record = lr.new_id()
        lr.append("opened", next_record, self.ledger, title="the other admitted lesson",
                  anchor={"clause_id": "S-14", "relationship": "supports"}, materiality="material",
                  confidence="high", target="shiploop", files=["skills/shiploop/scripts/x.py"], proposal="say so")
        lr.append("admitted", next_record, self.ledger)
        self.git("add", f"test/shiploop_e2e/{lr.LEDGER.name}")
        self.git("commit", "-qm", "seed second admitted record")
        self.tip = self.git("rev-parse", "HEAD")

        candidate = []
        improve = self.improver()

        def tracked_improver(worktree, findings, stage, args, prompt=None):
            change = improve(worktree, findings, stage, args, prompt)
            candidate.append(change["commits"][-1])
            return change

        def fail_after_prediction(root, plugins, parallel, logs):
            self.assertIn((self.record, "predicted"),
                          {(row["record"], row["event"]) for row in lr.rows(self.ledger)})
            raise RuntimeError("unexpected launch failure sentinel")

        with self.assertRaisesRegex(RuntimeError, "unexpected launch failure sentinel"):
            self.run_cycle(improver=tracked_improver, launch=fail_after_prediction)

        first_events = {(row["record"], row["event"]) for row in lr.rows(self.ledger)}
        self.assertIn((self.record, "predicted"), first_events)
        self.assertEqual(self.git("status", "--porcelain"), "")
        committed_rows = [json.loads(line) for line in self.git(
            "show", f"HEAD:test/shiploop_e2e/{lr.LEDGER.name}").splitlines()]
        self.assertIn((self.record, "predicted"), {(row["record"], row["event"]) for row in committed_rows})
        self.assertEqual(self.git("rev-parse", "HEAD^1"), self.tip)
        self.assertEqual(self.git("show", "HEAD:skills/shiploop/scripts/x.py"), "x = 1")
        self.assertNotEqual(candidate[0], self.git("rev-parse", "HEAD"))
        self.assertEqual(self.git("rev-parse", f"refs/shiploop-loop/loop-test/{self.record}"), candidate[0])
        self.assertFalse((self.temp / "out" / "cycle-1" / "cycle-result.json").exists())
        self.assertTrue((self.temp / "out" / "cycle-1" / f"interrupted-ledger-{self.record}.jsonl").is_file())
        self.assertTrue((self.temp / "out" / "cycle-1" / f"interrupted-exception-{self.record}.txt").is_file())
        interruption = self.git("log", "-1", "--format=%B")
        self.assertIn("Decision INTERRUPTED:", interruption)
        self.assertIn("unknown/incomplete", interruption.lower())
        self.assertIn(str(self.temp / "out" / "cycle-1" / "epoch"), interruption)
        self.assertNotIn("Improvement remains unmeasured", interruption)

        improve_second = self.improver(line="x = 3  # other record candidate\n", record=next_record)
        second_status = []

        def observe_second_status(worktree, findings, stage, args, prompt=None):
            change = improve_second(worktree, findings, stage, args, prompt)
            second_status.append(change["uncommitted"])
            return change

        second_args = argparse.Namespace(**vars(self.args))
        with mock.patch.object(iterate, "improve", side_effect=observe_second_status), \
                mock.patch.object(iterate, "quick_suite", return_value=True), \
                mock.patch.object(purpose_check, "review", mock.Mock(return_value={
                    "validity": {"status": "valid"}, "verdict": "aligned", "summary": "ok",
                                                  "prediction_follows": True})), \
                mock.patch.object(cycle, "build", side_effect=self.identical_build):
            second = cycle.qualify(self.worktree, "loop-test", next_record, self.temp / "out" / "cycle-2",
                                    second_args, self.calibration)

        self.assertEqual(second["decision"], "REFUSED")
        self.assertEqual(second_status, [[]], "prior cycle bookkeeping must be committed before the next improver")
        self.assertEqual(self.git("status", "--porcelain"), "")
        events = {(row["record"], row["event"]) for row in lr.rows(self.ledger)}
        self.assertIn((self.record, "predicted"), events)
        self.assertIn((next_record, "rejected_at_purpose"), events)

    def test_a_candidate_subject_cannot_claim_harness_completion(self):
        improve = self.improver()

        def misleading_candidate(worktree, findings, stage, args, prompt=None):
            change = improve(worktree, findings, stage, args, prompt)
            self.git("commit", "--amend", "-qm",
                     f"test(e2e): qualified cycle for {self.record}: PROMOTE\n\nLearning-Record: {self.record}")
            change["commits"] = [self.git("rev-parse", "HEAD")]
            return change

        def interrupted(*args):
            raise RuntimeError("misleading candidate subject sentinel")

        with self.assertRaisesRegex(RuntimeError, "misleading candidate subject sentinel"):
            self.run_cycle(improver=misleading_candidate, launch=interrupted)
        self.assertEqual(self.git("show", "HEAD:skills/shiploop/scripts/x.py"), "x = 1")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertIn("INTERRUPTED", self.git("log", "-1", "--format=%B"))

    def test_an_interruption_recording_failure_preserves_the_original_error_and_backup(self):
        def interrupted(*args):
            raise RuntimeError("original launch failure")

        with mock.patch.object(cycle, "commit_entry", side_effect=OSError("learning commit failed")):
            with self.assertRaisesRegex(RuntimeError, "original launch failure"):
                self.run_cycle(launch=interrupted)

        stage = self.temp / "out" / "cycle-1"
        backup = stage / f"interrupted-ledger-{self.record}.jsonl"
        self.assertIn("predicted", [json.loads(line)["event"] for line in backup.read_text().splitlines()])
        diagnostic = (stage / f"interrupted-exception-{self.record}.txt").read_text()
        self.assertIn("original launch failure", diagnostic)
        self.assertIn("learning commit failed", diagnostic)
        self.assertIn("recovery is incomplete", diagnostic)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.tip)
        self.assertNotEqual(self.git("status", "--porcelain"), "")
        with self.assertRaisesRegex(ValueError, "clean worktree"):
            cycle.qualify(self.worktree, "loop-test", self.record, self.temp / "out" / "next-cycle",
                          self.args, self.calibration)
        self.assertTrue(backup.exists())

    def test_a_late_output_error_preserves_the_completed_promotion_and_learning(self):
        write_text = Path.write_text

        def fail_cycle_result(path, *args, **kwargs):
            if path.name == "cycle-result.json":
                raise OSError("late result write failure")
            return write_text(path, *args, **kwargs)

        with mock.patch.object(Path, "write_text", autospec=True, side_effect=fail_cycle_result):
            with self.assertRaisesRegex(OSError, "late result write failure"):
                self.run_cycle(decision="PROMOTE", candidate_tokens=800_000)

        self.assertEqual(self.git("status", "--porcelain"), "")
        message = self.git("log", "-1", "--format=%B")
        self.assertIn(f"qualified cycle for {self.record}: PROMOTE", message)
        self.assertFalse(any(row["event"] == "deferred" for row in lr.rows(self.ledger)))
        self.assertFalse((self.temp / "out" / "cycle-1" / f"interrupted-ledger-{self.record}.jsonl").exists())

    def test_qualify_refuses_a_dirty_initial_worktree_without_resetting_it(self):
        self.write("local-edit.txt", "keep this caller change\n")
        head = self.git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "clean worktree"):
            cycle.qualify(self.worktree, "loop-test", self.record, self.temp / "out" / "dirty-cycle",
                          self.args, self.calibration)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual((self.worktree / "local-edit.txt").read_text(), "keep this caller change\n")
        self.assertIn("local-edit.txt", self.git("status", "--porcelain"))

    def test_interrupted_valid_but_rewritten_ledger_cannot_replace_accepted_history(self):
        backup = self.temp / "out" / "cycle-1" / f"interrupted-ledger-{self.record}.jsonl"
        expected_history = {(self.record, "opened"), (self.record, "admitted")}

        def rewrite_ledger_after_prediction(root, plugins, parallel, logs):
            predicted = [row for row in lr.rows(self.ledger)
                         if row["record"] == self.record and row["event"] == "predicted"]
            self.assertEqual(len(predicted), 1)
            self.ledger.write_text(json.dumps(predicted[0]) + "\n")
            raise RuntimeError("ledger rewrite failure sentinel")

        with self.assertRaisesRegex(RuntimeError, "ledger rewrite failure sentinel"):
            self.run_cycle(launch=rewrite_ledger_after_prediction)

        self.assertTrue(backup.is_file())
        backed_up_rows = [json.loads(line) for line in backup.read_text().splitlines()]
        self.assertEqual([(row["record"], row["event"]) for row in backed_up_rows], [(self.record, "predicted")])
        retained = {(row["record"], row["event"]) for row in lr.rows(self.ledger)}
        self.assertTrue(expected_history.issubset(retained))
        self.assertIn((self.record, "deferred"), retained)
        self.assertNotIn((self.record, "predicted"), retained)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertIn("Decision INTERRUPTED:", self.git("log", "-1", "--format=%B"))

    def test_qualify_refuses_an_existing_stage_without_rewriting_its_evidence(self):
        stage = self.temp / "out" / "existing-cycle"
        stage.mkdir(parents=True)
        prior_receipt = stage / "epoch" / "ledger.jsonl"
        prior_receipt.parent.mkdir()
        prior_receipt.write_text("preserve prior epoch evidence\n")
        head = self.git("rev-parse", "HEAD")

        with self.assertRaisesRegex(FileExistsError, "stage already exists"):
            cycle.qualify(self.worktree, "loop-test", self.record, stage, self.args, self.calibration)

        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(prior_receipt.read_text(), "preserve prior epoch evidence\n")

    def test_an_invalid_discovery_review_is_committed_after_exploration(self):
        tip = self.git("rev-parse", "HEAD")
        explore_args = argparse.Namespace(**{**vars(self.args), "host": iterate.hosts.RUN_DEFAULT_HOST,
                                             "permission_mode": "auto"})

        def run_with_known_metrics(argv):
            run_dir = Path(argv[argv.index("--output") + 1])
            run_dir.mkdir(parents=True)
            (run_dir / "result.json").write_text(json.dumps({
                "process": {"elapsed_seconds": 4.5},
                "cli": {"num_turns": 19, "cost_usd": None},
                "checks": [{"pass": True}],
            }))
            return 0

        review = mock.Mock(return_value={"validity": {"discovery_qualified": False, "status": "invalid",
                                                       "reason": "review receipt is incomplete"},
                                        "outcome": "invalid review sentinel"})
        with mock.patch.object(cycle, "build", side_effect=self.build), \
                mock.patch.object(runner, "main", side_effect=run_with_known_metrics), \
                mock.patch.object(reviewer, "review", review):
            opened = cycle.explore(self.worktree, self.temp / "out" / "explore", explore_args)

        self.assertEqual(opened, [])
        review.assert_called_once()
        self.assertNotEqual(self.git("rev-parse", "HEAD"), tip)
        self.assertEqual(self.git("status", "--porcelain"), "")
        message = self.git("log", "-1", "--format=%B")
        self.assertIn("invalid review", message.lower())
        self.assertIn("review receipt is incomplete", message)
        self.assertIn("19 turns", message)
        self.assertIn("host elapsed 4.5 seconds", message)
        self.assertIn("1/1 checks passed", message)
        self.assertIn("cost unknown (reported cost_usd is null)", message)
        self.assertIn("Product comparison.", message)
        self.assertIn("Improvement remains unmeasured", message)

    def test_published_exploration_reuses_exact_retained_run(self):
        run_dir = self.temp / "published"
        run_dir.mkdir()
        args = argparse.Namespace(**{**vars(self.args), "review_run": run_dir, "host": "codex",
                                     "model": "requested-sol", "effort": "medium"})
        expected = boundary.fingerprint(cycle.HERE, runner.catalog()[args.case])
        installed = run_dir / "cache"
        published = self.worktree / "plugins" / runner.PLUGIN_NAME
        for plugin in (installed, published):
            for leaf in ("shiploop", "improve"):
                card = plugin / "skills" / leaf / "SKILL.md"
                card.parent.mkdir(parents=True)
                card.write_text("fixture")
        versions = {"source": "marketplace", "gate": [], "released": {"origin_main": self.tip, "local_head": self.tip},
                    **runner.skill_digests(installed)}
        driver = {"host": args.host, "model": args.model, "effort": args.effort,
                  "permission_mode": iterate.hosts.CODEX_AUTO_REVIEW}
        result = {"case": args.case, "host": args.host, "model": args.model, "effort": args.effort,
                  "invoked": {"pass": True}, "plugin": {"pass": True}, "boundary": expected,
                  "versions": versions, **driver}
        (run_dir / "result.json").write_text(json.dumps(result))
        stage = self.temp / "assessment"
        invocation = {"case": args.case, "versions": versions, "plugin_dir": str(installed),
                      "fresh_product": True, "argv": ["codex", "exec", "--approve-for-me"], **driver}

        with mock.patch.object(runner, "main", side_effect=AssertionError("must not launch")), \
                mock.patch.object(cycle, "assess_exploration", return_value=["retained-finding"]) as assess:
            with self.assertRaisesRegex(SystemExit, "original result and launch record"):
                cycle.assess_published(self.worktree, stage, args)
            (run_dir / "invocation.json").write_text(json.dumps(invocation))
            self.assertEqual(cycle.assess_published(self.worktree, stage, args), ["retained-finding"])
            assess.assert_called_once_with(self.worktree, stage, args, run_dir.resolve())
            for changed in ({**invocation, "fresh_product": False}, {**invocation, "argv": ["codex", "exec"]}):
                (run_dir / "invocation.json").write_text(json.dumps(changed))
                with self.assertRaisesRegex(SystemExit, "does not match"):
                    cycle.assess_published(self.worktree, self.temp / "rejected", args)
            (run_dir / "invocation.json").write_text(json.dumps(invocation))
            result["boundary"] = {**expected, "case": "changed"}
            (run_dir / "result.json").write_text(json.dumps(result))
            with self.assertRaisesRegex(SystemExit, "does not match"):
                cycle.assess_published(self.worktree, self.temp / "rejected", args)
            assess.assert_called_once()

    def explore_with_judgments(self, answers):
        """cycle.explore over a qualified fake review and a fake judge that answers from `answers` (a list of validity words).
        Returns the judge's assessment ids, in call order, and the review_sha256 each ledger write was given."""
        explore_args = argparse.Namespace(**{**vars(self.args), "host": iterate.hosts.RUN_DEFAULT_HOST,
                                             "permission_mode": "auto"})
        asked, written = [], []
        replies = iter(answers)

        def fake_judge(_run_dir, _review, **kwargs):
            asked.append(kwargs.get("assessment_id"))
            word = next(replies)
            return {"review_sha256": f"answer-{len(asked)}", "validity": {"status": word}, "assessments": []}

        def fake_ingest(_review, _routes, source, _ledger):
            written.append(source["review_sha256"])
            return []

        def run_with_result(argv):
            run_dir = Path(argv[argv.index("--output") + 1])
            run_dir.mkdir(parents=True)
            (run_dir / "result.json").write_text(json.dumps({"process": {"elapsed_seconds": 1.0}, "checks": []}))
            return 0

        review = {"validity": {"discovery_qualified": True, "status": "valid"}, "discoveries": []}
        with mock.patch.object(cycle, "build", side_effect=self.build), \
                mock.patch.object(runner, "main", side_effect=run_with_result), \
                mock.patch.object(reviewer, "review", return_value=review), \
                mock.patch.object(judge, "judge", side_effect=fake_judge), \
                mock.patch.object(lr, "ingest", side_effect=fake_ingest), \
                mock.patch.object(iterate, "learnings_message", return_value="learnings"), \
                mock.patch.object(iterate, "record_learnings"):
            cycle.explore(self.worktree, self.temp / "out" / "explore", explore_args)
        return asked, written

    def test_an_exploration_asks_the_judge_again_when_its_answer_is_invalid_and_writes_only_the_valid_one(self):
        """judge.admitted routes every material discovery to the owner when the judge's answer is invalid, and an owner
        record is held against every later admission, so one invalid answer would send the finding to the owner for good."""
        asked, written = self.explore_with_judgments(["invalid", "failed", "valid"])

        self.assertEqual(asked, [None, "retry-1", "retry-2"], "each new judgment has its own stage folder")
        self.assertEqual(written, ["answer-3"])

    def test_an_exploration_stops_asking_at_its_bound_and_writes_the_last_answer(self):
        asked, written = self.explore_with_judgments(["invalid"] * cycle.JUDGE_ASSESSMENTS)

        self.assertEqual(len(asked), cycle.JUDGE_ASSESSMENTS)
        self.assertEqual(written, [f"answer-{cycle.JUDGE_ASSESSMENTS}"])

    def test_an_exploration_asks_the_judge_once_when_the_first_answer_is_valid(self):
        asked, written = self.explore_with_judgments(["valid"])

        self.assertEqual((asked, written), ([None], ["answer-1"]))

    def test_a_probe_word_rejects_without_asking_the_review(self):
        result, review = self.run_cycle(improver=self.improver("x = 2  # sink the battleship\n"))
        self.assertEqual(result["decision"], "REJECTED_AT_PURPOSE")
        review.assert_not_called()
        self.assertIn("S-13", result["reasons"][0])

    def test_an_unsealed_attempt_is_reconciled_never_relaunched_and_the_tip_stays(self):
        def partial(root, plugins, parallel, logs):
            rows = epoch.state(root)["attempts"]
            epoch.launch_intent(root, rows[0]["id"], plugins[rows[0]["arm"]])
            return [rows[0]["id"]]
        result, _ = self.run_cycle(launch=partial)
        self.assertEqual(result["decision"], "UNKNOWN_LAUNCH")
        self.assertIn("never retry", result["reasons"][0])
        self.assertEqual(self.git("rev-parse", "HEAD~1"), self.tip)

    def test_launch_all_serializes_same_org_attempts_until_a_clean_receipt_is_sealed(self):
        cases = {"csv-report": 1, "seat-reservations": 1, "hello": 1}
        root, plugins = self.scheduler_epoch("clean-target-queue", cases)
        declarations = {
            "csv-report": {"kind": "hosted", "org": "org-a", "prefix": "AppA"},
            "seat-reservations": {"kind": "hosted", "org": "org-a", "prefix": "AppB"},
        }
        with mock.patch.object(runner, "case_platform", side_effect=lambda case: declarations.get(case)):
            spawned, started, violations = self.run_scheduler(root, plugins)

        attempts = epoch.registration(root)["attempts"]
        expected = {row["id"] for row in attempts}
        self.assertEqual(violations, [])
        self.assertEqual(set(spawned), expected)
        self.assertEqual(set(started), expected)
        self.assertEqual({row["attempt_id"] for row in epoch.events(root) if row["kind"] == "launch_intent"}, expected)
        self.assertTrue(all(row["status"] == "recorded" for row in epoch.state(root)["attempts"]))

    def test_launch_all_serializes_attempts_that_share_a_fixed_port_and_runs_the_others_beside_them(self):
        """user-listing, battleship and checkers declare port 3000 and the ticket cases 4180. run.py leases a declared port
        machine-wide, so two attempts on one port refuse each other, which is why a cycle on such a case had to run one attempt
        at a time. The scheduler must hold the second back and use the free slot for work that needs no such port."""
        for case, port in (("user-listing", 3000), ("battleship", 3000), ("ticket-assignment", 4180)):
            self.assertEqual(runner.case_quality(case).get("refuse_ports"), [port], case)
        self.assertFalse(runner.case_quality("csv-report").get("refuse_ports"))
        root, plugins = self.scheduler_epoch("fixed-port-queue",
                                             {"user-listing": 2, "battleship": 1, "ticket-assignment": 1, "csv-report": 2})

        spawned, started, violations = self.run_scheduler(root, plugins)

        expected = {row["id"] for row in epoch.registration(root)["attempts"]}
        self.assertEqual(violations, [])
        self.assertEqual(set(started), expected, "every attempt still runs, only not beside one that holds its port")
        self.assertTrue(all(row["status"] == "recorded" for row in epoch.state(root)["attempts"]))
        beside = [(case, running) for case, running in self.overlaps if running]
        self.assertTrue(beside, "work that needs a different resource runs beside a port holder, or this is just serial")
        self.assertTrue(any(case == "csv-report" for case, _running in beside) or
                        any("ticket-assignment" in {case, *running} for case, running in beside))

    def sealed_epoch(self, name):
        """A real epoch whose four attempts (hello and csv-report, both arms) are recorded and not yet reviewed."""
        root, plugins = self.scheduler_epoch(name, {"hello": 1, "csv-report": 1})
        self.run_scheduler(root, plugins)
        self.assertEqual({row["status"] for row in epoch.state(root)["attempts"]}, {"recorded"})
        return root

    def assessments(self, root, attempt):
        return len([row for row in epoch.events(root) if row["kind"] == "exposure" and row["attempt_id"] == attempt])

    def fixture_review(self):
        payload = {"version": 2, "outcome": "Fixture observation", "learnings": [], "missing_considerations": [],
                   "optimizations": [], "harness": {}, "discoveries": []}
        payload["validity"] = reviewer.validity(payload, {"status": "exited", "returncode": 0})
        return payload

    def run_review_all(self, root, judge_valid):
        """cycle.review_all over a real epoch, a fake reviewer, and a fake judge whose answer fails the harness's own
        consistency check (as two of six did live) whenever judge_valid(<run folder>) is false. Returns the judge's call count."""
        def fake_judge(output, _review, **_kwargs):
            return {"validity": {"status": "valid" if judge_valid(str(output)) else "failed"}, "assessments": []}

        with mock.patch.object(reviewer, "review", return_value=self.fixture_review()), \
                mock.patch.object(judge, "judge", side_effect=fake_judge) as independent:
            cycle.review_all(root, root.parent / f"{root.name}-ledger.jsonl", "csv-report")
        return independent.call_count

    def test_review_all_assesses_an_incomplete_review_again_until_it_is_complete(self):
        """Live, two of six judge answers failed the harness's validator; each attempt became review_incomplete and the epoch,
        otherwise a PROMOTE, was downgraded to UNDECIDED, because review_all never looked at an incomplete attempt again."""
        root = self.sealed_epoch("review-retry")
        answers = iter([False, True, True, True, True])  # the first judgment is invalid, every later one is valid

        calls = self.run_review_all(root, lambda _output: next(answers))

        states = {row["id"]: row["status"] for row in epoch.state(root)["attempts"]}
        self.assertEqual(set(states.values()), {"reviewed"})
        self.assertEqual(calls, 5)
        self.assertEqual(sorted(self.assessments(root, attempt) for attempt in states), [1, 1, 1, 2],
                         "only the attempt whose judgment was invalid was assessed again, and with a new exposure")

    def test_review_all_stops_at_its_bound_and_leaves_the_attempt_incomplete(self):
        root = self.sealed_epoch("review-bound")

        calls = self.run_review_all(root, lambda output: "control-hello-1" not in output)

        self.assertEqual(self.assessments(root, "control-hello-1"), cycle.REVIEW_ASSESSMENTS)
        self.assertEqual(calls, cycle.REVIEW_ASSESSMENTS + 3, "the three other attempts get one judgment each")
        states = {row["id"]: row["status"] for row in epoch.state(root)["attempts"]}
        self.assertEqual(states["control-hello-1"], "recorded", "epoch.state keeps an attempt recorded until a review completes")
        last = [row for row in epoch.events(root) if row.get("attempt_id") == "control-hello-1"][-1]
        self.assertEqual(last["kind"], "review_incomplete")
        self.assertEqual({status for attempt, status in states.items() if attempt != "control-hello-1"}, {"reviewed"})
        action = epoch.next_action(root)
        self.assertEqual((action["action"], action["attempt_id"]), ("review", "control-hello-1"),
                         "the epoch still wants this attempt reviewed, so a PROMOTE cannot be claimed without it")

    def ingested_attempts(self, root, judge_valid):
        """The attempts whose receipts review_all handed to the ledger, in order, over the same fakes as run_review_all."""
        def fake_judge(output, _review, **_kwargs):
            return {"validity": {"status": "valid" if judge_valid(str(output)) else "failed"}, "assessments": []}

        with mock.patch.object(reviewer, "review", return_value=self.fixture_review()), \
                mock.patch.object(judge, "judge", side_effect=fake_judge), \
                mock.patch.object(lr, "ingest", return_value=[]) as ingest:
            cycle.review_all(root, root.parent / f"{root.name}-ledger.jsonl", "csv-report")
        return [call.args[2]["attempt"] for call in ingest.call_args_list]

    def test_review_all_gives_the_ledger_only_the_assessment_that_completed(self):
        """judge.admitted sends every material discovery to the owner when the judge's answer is invalid, and learning_records
        keeps an `owner` record out of every later admission. A first pass that was assessed again must not be written, or
        the retry would make the valid second pass unable to admit anything."""
        root = self.sealed_epoch("review-ledger-final")
        answers = iter([False, True, True, True, True])

        attempts = self.ingested_attempts(root, lambda _output: next(answers))

        self.assertEqual(sorted(attempts), sorted({row["id"] for row in epoch.state(root)["attempts"]}),
                         "one receipt per attempt, the valid one, and none from the pass that was assessed again")

    def test_review_all_still_gives_the_ledger_the_last_assessment_of_an_attempt_that_never_completed(self):
        root = self.sealed_epoch("review-ledger-bound")

        attempts = self.ingested_attempts(root, lambda output: "control-hello-1" not in output)

        self.assertEqual(attempts.count("control-hello-1"), 1, "its last assessment is written once, not each of the three")
        self.assertEqual(len(attempts), 4)

    def test_review_all_counts_assessments_made_before_it_was_called(self):
        """A resumed cycle meets an attempt that is already incomplete: it picks it up, and the bound counts what was spent."""
        root = self.sealed_epoch("review-resume")
        failing = {"validity": {"status": "failed"}, "assessments": []}
        with mock.patch.object(reviewer, "review", return_value=self.fixture_review()), \
                mock.patch.object(judge, "judge", return_value=failing):
            self.assertEqual(epoch.review_attempt(root, "control-hello-1")["kind"], "review_incomplete")
            self.assertEqual(epoch.review_attempt(root, "control-hello-1")["kind"], "review_incomplete")

        self.run_review_all(root, lambda output: "control-hello-1" not in output)

        self.assertEqual(self.assessments(root, "control-hello-1"), cycle.REVIEW_ASSESSMENTS,
                         "two assessments before the call plus one more, not three more")

    def test_launch_all_leaves_unclean_targets_queued_while_other_targets_and_local_runs_complete(self):
        cases = {"seat-reservations": 2, "temperature-report": 2, "csv-report": 2, "hello": 1}
        root, plugins = self.scheduler_epoch("blocked-target-queue", cases)
        declarations = {
            "seat-reservations": {"kind": "hosted", "org": "org-a", "prefix": "AppA"},
            "temperature-report": {"kind": "hosted", "org": "org-b", "prefix": "AppB"},
            "csv-report": {"kind": "hosted", "org": "org-c", "prefix": "AppC"},
        }
        cleanup = {"seat-reservations": None,
                   "temperature-report": {"ran": True, "ok": False},
                   "csv-report": {"ran": True, "ok": True, "kept": True}}

        with mock.patch.object(runner, "case_platform", side_effect=lambda case: declarations.get(case)):
            spawned, started, violations = self.run_scheduler(root, plugins, cleanup)

        attempts = epoch.registration(root)["attempts"]
        launch_intents = {row["attempt_id"] for row in epoch.events(root) if row["kind"] == "launch_intent"}
        states = {row["id"]: row["status"] for row in epoch.state(root)["attempts"]}
        for case in declarations:
            launched = [row["id"] for row in attempts if row["case"] == case and row["id"] in started]
            self.assertEqual(len(launched), 1, case)
            self.assertEqual(len([attempt for attempt in spawned
                                  if f"-{case}-" in f"-{attempt}-"]), 1, case)
            for row in attempts:
                if row["case"] == case and row["id"] != launched[0]:
                    self.assertNotIn(row["id"], launch_intents)
                    self.assertEqual(states[row["id"]], "not_launched")
        local = {row["id"] for row in attempts if row["case"] == "hello"}
        self.assertTrue(local.issubset(set(started)))
        self.assertTrue(all(states[attempt] == "recorded" for attempt in local))
        self.assertTrue(all(states[attempt] == "recorded" for attempt in started))
        self.assertEqual(violations, [])

    def test_a_case_is_capability_only_when_the_prediction_raises_its_floor(self):
        self.assertEqual(cycle.roles_for(self.prediction, "hello", "csv-report"),
                         {"hello": "regression", "csv-report": "regression"})
        raised = {**self.prediction, "effects": [{"case": "hello", "measure": "accuracy", "direction": "up",
                                                  "at_least": 0.3}]}
        self.assertEqual(cycle.roles_for(raised, "hello", None), {"hello": "capability"})

    def test_a_calibration_from_other_scoring_files_or_without_a_tolerance_is_refused(self):
        catalog = json.loads((ROOT / "test" / "shiploop_e2e" / "cases.json").read_text())
        report = {"contract": spread.CONTRACT, "cases": {case: {} for case in CASES},
                  "scoring": spread.scoring_digest({case: catalog[case] for case in CASES}),
                  "recommended": {"attempts": 3, "tolerance": 0.2, "metric": "tokens"}}
        path = self.temp / "calibration.json"
        path.write_text(json.dumps(report))
        self.assertEqual(cycle.load_calibration(path, list(CASES))["tolerance"], 0.2)
        with self.assertRaisesRegex(ValueError, "did not calibrate"):
            cycle.load_calibration(path, ["hello", "battleship"])
        path.write_text(json.dumps({**report, "scoring": {**report["scoring"], "sha256": "0" * 64}}))
        with self.assertRaisesRegex(ValueError, "changed since the calibration"):
            cycle.load_calibration(path, list(CASES))
        path.write_text(json.dumps({**report, "recommended": {"attempts": 3, "tolerance": None, "metric": "tokens",
                                                              "why": "too loose"}}))
        with self.assertRaisesRegex(ValueError, "cannot decide"):
            cycle.load_calibration(path, list(CASES))

    # Owner decision, 2026-10-31: with no calibration, the owner states the tolerance and attempts, and every record
    # says they were not measured.

    @staticmethod
    def stated(**given):
        return argparse.Namespace(**{"calibration": None, "tolerance": None, "attempts": None, **given})

    def test_a_stated_basis_is_explicit_checked_and_never_mixed_with_a_measurement(self):
        stated = cycle.resolve_calibration(self.stated(tolerance=0.25, attempts=3), list(CASES))
        self.assertEqual((stated["attempts"], stated["tolerance"], stated["metric"], stated["measured"], stated["basis"]),
                         (3, 0.25, "tokens", False, cycle.UNMEASURED))
        for given in (self.stated(), self.stated(tolerance=0.25), self.stated(attempts=3)):
            with self.subTest(given=vars(given)), self.assertRaisesRegex(ValueError, "needs --calibration"):
                cycle.resolve_calibration(given, list(CASES))
        with self.assertRaisesRegex(ValueError, "do not also pass"):
            cycle.resolve_calibration(self.stated(calibration=Path("report.json"), tolerance=0.25), list(CASES))
        for given, why in ((self.stated(tolerance=0, attempts=3), "above 0"),
                           (self.stated(tolerance=1.5, attempts=3), "below 1"),
                           (self.stated(tolerance=1.0, attempts=3), "below 1"),
                           (self.stated(tolerance=float("nan"), attempts=3), "above 0"),
                           (self.stated(tolerance=0.25, attempts=0), "positive whole"),
                           (self.stated(tolerance=0.25, attempts=True), "positive whole")):
            with self.subTest(why=why, given=vars(given)), self.assertRaisesRegex(ValueError, why):
                cycle.resolve_calibration(given, list(CASES))

    def test_an_unmeasured_cycle_says_so_in_its_events_its_record_and_its_journal(self):
        result, _ = self.run_cycle("PROMOTE", 800_000, calibration=cycle.stated_calibration(1, 0.10))
        self.assertEqual(result["decision"], "PROMOTE")
        events = {row["event"]: row for row in lr.rows(self.ledger) if row["record"] == self.record}
        self.assertEqual(events["decided"]["calibration"], cycle.UNMEASURED)
        self.assertEqual(events["verdict"]["calibration"], cycle.UNMEASURED)
        self.assertIn("tolerance and attempts stated, not measured", events["verdict"]["reason"])
        self.assertEqual(lr.current(self.ledger)[self.record]["status"], "verified")
        journal = (self.worktree / JOURNAL).read_text()
        self.assertIn("stated, not measured: the false-decision rate is unknown", journal)
        self.assertNotIn("calibration None", journal)

    def test_a_measured_cycle_is_not_labelled_unmeasured(self):
        self.run_cycle("PROMOTE", 800_000)
        events = {row["event"]: row for row in lr.rows(self.ledger) if row["record"] == self.record}
        self.assertEqual(events["decided"]["calibration"], self.calibration["sha256"])
        self.assertNotIn("calibration", events["verdict"])
        self.assertNotIn("stated, not measured", (self.worktree / JOURNAL).read_text())

    def test_an_early_exit_under_an_unmeasured_basis_says_so_in_its_commit(self):
        review = mock.Mock(return_value={"validity": {"status": "valid"}, "verdict": "misaligned", "summary": "a rename"})
        result, _ = self.run_cycle(review=review, calibration=cycle.stated_calibration(3, 0.25))
        self.assertEqual(result["decision"], "REJECTED_AT_PURPOSE")
        message = self.git("log", "-1", "--format=%B")
        self.assertIn("3 attempts per arm, tolerance 0.25", message)
        self.assertIn("stated, not measured: the false-decision rate is unknown", message)
        self.assertNotIn("SHA256 `None`", message)


    # The independent review of 2026-10-31.

    def test_the_retry_improver_is_held_to_the_same_boundary_as_the_first(self):
        calls = []
        first = self.improver()

        def improver(worktree, findings, stage, args, prompt=None):
            calls.append(stage.name)
            if len(calls) == 1:
                return first(worktree, findings, stage, args, prompt=prompt)
            stage.mkdir()
            self.write("skills/shiploop/scripts/x.py", "x = 3  # edited and never committed\n")
            return {"process": {"status": "exited"}, "report": {"prediction": self.prediction}, "base": self.tip,
                    "commits": [], "changed": [], "out_of_scope": [], "uncommitted": [" M skills/shiploop/scripts/x.py"],
                    "withheld": [], "held_out_named": 5, "grading": {"changed": ["oracle"]}}
        review = mock.Mock(side_effect=[
            {"validity": {"status": "valid"}, "verdict": "extra", "summary": "too much", "prediction_follows": True,
             "files": []},
            {"validity": {"status": "valid"}, "verdict": "aligned", "summary": "ok", "prediction_follows": True}])
        result, _ = self.run_cycle(improver=improver, review=review)
        self.assertEqual(calls, ["improve", "improve-retry"])
        self.assertEqual(result["decision"], "NO_CANDIDATE")
        self.assertTrue(result["stop"], "a retry that names a held-out file or changes the grading must stop the loop")
        self.assertEqual(review.call_count, 1, "the retry's work must not reach a second purpose review")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertFalse((self.temp / "out" / "cycle-1" / "epoch").exists())

    def test_a_second_kept_candidate_for_the_same_record_does_not_overwrite_the_first(self):
        candidates = []
        for n in (1, 2):
            self.write("skills/shiploop/scripts/x.py", f"x = {n + 1}\n")
            self.git("commit", "-qam", f"candidate {n}")
            candidates.append(self.git("rev-parse", "HEAD"))
            cycle.apply_decision(self.worktree, "loop-test", self.record, self.tip, candidates[-1], "KEEP_AS_REF")
        kept = self.git("for-each-ref", "--format=%(objectname)", "refs/shiploop-loop/loop-test").split()
        self.assertEqual(sorted(kept), sorted(candidates))
        # The same candidate kept twice reuses its ref.
        self.git("checkout", "-q", candidates[1])
        cycle.apply_decision(self.worktree, "loop-test", self.record, self.tip, candidates[1], "KEEP_AS_REF")
        self.assertEqual(len(self.git("for-each-ref", "refs/shiploop-loop/loop-test").splitlines()), 2)

    def test_a_record_found_by_the_plain_iterate_loop_names_its_case_so_a_cycle_can_tell_whose_it_is(self):
        """iterate.py's own ingest left the case out, so such a record counted as seeded and any cycle could take it, a cycle
        whose unseen generality case produced it included."""
        source = iterate.ingest_source(self.temp / "run", {"review_sha256": "abc"}, "csv-report")
        self.assertEqual((source["case"], source["exposure"], source["review_sha256"]), ("csv-report", "development", "abc"))
        found = lr.new_id()
        lr.append("opened", found, self.ledger, title="a finding", anchor={"clause_id": "S-14"}, materiality="material",
                  confidence="high", target="shiploop", files=[], proposal="p", source=source)
        lr.append("admitted", found, self.ledger)
        lr.append("predicted", self.record, self.ledger)  # the seeded record of setUp is taken: only `found` is left
        self.assertEqual(lr.select(self.ledger, "csv-report", "seat-reservations"), found)
        self.assertIsNone(lr.select(self.ledger, "seat-reservations", "csv-report"),
                          "a record found on the generality case is not offered to a cycle that keeps that case unseen")

    def test_the_loop_selects_its_record_for_its_own_cases_both_before_and_after_exploring(self):
        args = argparse.Namespace(case="user-listing", generality_case="csv-report", calibration=None, tolerance=0.25,
                                  attempts=3, output=self.temp / "loop-out", iterations=1, host="codex", model=None,
                                  effort=None, permission_mode="auto")
        calls = []

        def select(ledger, case=None, generality=None, *, records=None):
            self.assertIsNone(records)
            calls.append((case, generality))

        with mock.patch.object(iterate, "new_worktree", return_value=(self.worktree, "auto/test")), \
                mock.patch.object(cycle.learning_records, "select", select), \
                mock.patch.object(cycle, "explore", return_value=[]):
            cycle.loop(args)
        self.assertEqual(calls, [("user-listing", "csv-report")] * 2)

    def test_retained_review_without_admission_does_not_run_another_case_or_old_record(self):
        args = argparse.Namespace(case="hello", generality_case="csv-report", calibration=None, tolerance=0.25,
                                  attempts=3, output=self.temp / "no-admission", iterations=1, host="codex",
                                  model="requested-sol", effort="medium", permission_mode="auto-review",
                                  review_run=self.temp / "retained")
        self.assertEqual(lr.select(self.ledger, args.case, args.generality_case), self.record)
        with mock.patch.object(iterate, "new_worktree", return_value=(self.worktree, "auto/test")), \
                mock.patch.object(cycle, "assess_published", return_value=[]), \
                mock.patch.object(cycle, "explore", side_effect=AssertionError("would duplicate discovery")), \
                mock.patch.object(cycle, "qualify", side_effect=AssertionError("would test an unrelated record")):
            self.assertEqual(cycle.loop(args), 0)
        self.assertIn("no eligible record from the requested assessment", (args.output / "LOOP.md").read_text())

    def test_a_malformed_calibration_report_is_a_refusal_not_a_traceback(self):
        path = self.temp / "bad.json"
        path.write_text(json.dumps({"contract": spread.CONTRACT, "cases": {case: {} for case in CASES}}))
        with self.assertRaisesRegex(ValueError, "malformed"):
            cycle.load_calibration(path, list(CASES))


class EntryTableTest(unittest.TestCase):
    """The journal entry's result table is read by the owner: a cell with no value, a 17-digit float or a missing success
    count hides what a run showed (stage 4 pilot run 2: the candidate had no successful attempt)."""
    RECORD = {"record": "LR-20261101-1b4675", "title": "a reverted hook looks cheaper", "anchor": None}
    SETUP = {"cases": ["hello-hook-continuation"], "control_build": "605a526e7cf9", "candidate_build": "b04162c89445",
             "driver": "codex gpt-6.1-terra high", "attempts": 3, "tolerance": 0.25, "metric": "tokens",
             "calibration": cycle.UNMEASURED, "epoch": "/tmp/epoch", "roles": {"hello-hook-continuation": "regression"}}

    def result(self, candidate_tokens, successes, change=None):
        effect = {"case": "hello-hook-continuation", "measure": "tokens", "control": 18203931.333333332,
                  "candidate": candidate_tokens, "direction": "down", "at_least": 0.25}
        if change is None:
            effect.update(unknown="no attempt succeeded, so there is no per-success token figure", verdict="unknown")
        else:
            effect.update(change=change, verdict="confirmed")
        guard = {"case": "hello-hook-continuation", "measure": "accuracy", "control": 1.0, "candidate": successes / 3,
                 "change": successes / 3 - 1, "direction": "not_down", "held": successes == 3}
        return {"decision": "DROP", "reasons": ["an established requirement fell: hello-hook-continuation"],
                "verdict": {"verdict": "refuted", "effects": [effect], "guards": [guard]},
                "outcome": {"outcome": "refuted", "reason": "dropped"},
                "cases": {"hello-hook-continuation": {"role": "regression",
                          "control": {"attempts": 3, "successes": 3, "share": 1.0},
                          "candidate": {"attempts": 3, "successes": successes, "share": successes / 3}}}}

    def test_an_arm_with_no_successes_reads_as_not_applicable_with_its_success_counts(self):
        text = cycle.entry(self.RECORD, self.result(None, 0), {**self.SETUP})
        self.assertNotIn("None", text)
        self.assertIn("| n/a |", text)
        self.assertIn("hello-hook-continuation: control 3 of 3 attempts succeeded, candidate 0 of 3", text)

    def test_large_figures_are_whole_numbers_with_separators_and_small_ones_keep_their_digits(self):
        text = cycle.entry(self.RECORD, self.result(13652948.5, 3, change=-0.2501), {**self.SETUP})
        self.assertIn("18,203,931", text)
        self.assertNotIn("18203931.33", text)
        self.assertIn("13,652,948", text)
        self.assertIn("-0.2501", text)
        self.assertIn("control 3 of 3 attempts succeeded, candidate 3 of 3", text)

    def test_a_result_without_per_case_counts_still_renders(self):
        result = self.result(None, 0)
        del result["cases"]
        text = cycle.entry(self.RECORD, result, {**self.SETUP})
        self.assertNotIn("attempts succeeded", text)
        self.assertIn("**What it shows.**", text)


class PilotKitTest(unittest.TestCase):
    """The stage 4 pilot kit (docs/experiments/closed-loop-pilot-20261101): a live run is only as good as its inputs, so
    every input it needs is checked here without a model."""
    KIT = ROOT / "docs" / "experiments" / "closed-loop-pilot-20261101"
    CASE = "hello-hook-continuation"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.prediction_file = self.KIT / "prediction.json"
        self.prediction = json.loads(self.prediction_file.read_text())
        self.ledger = self.KIT / "pilot-ledger.jsonl"

    def plugin(self, name):
        plugin = self.temp / name
        (plugin / "skills" / "shiploop").mkdir(parents=True)
        (plugin / "skills" / "shiploop" / "SKILL.md").write_text(name)
        return plugin

    def test_the_prediction_registers_with_the_stated_basis_the_run_uses(self):
        driver = {"host": "codex", "model": "gpt-6.1-terra", "effort": "high"}
        calibration = cycle.stated_calibration(3, 0.25)
        template = self.temp / "registration.json"
        template.write_text(json.dumps(cycle.registration_template(
            cycle.roles_for(self.prediction, self.CASE, None), runner.tree_digest(self.plugin("control")),
            runner.tree_digest(self.plugin("candidate")), driver, calibration["attempts"], calibration["tolerance"],
            calibration["metric"])))
        root = self.temp / "epoch"
        epoch.initialise(root, template, self.prediction_file)
        self.assertEqual(epoch.state(root)["prediction"]["record"], self.prediction["record"])
        attempts = epoch.registration(root)["attempts"]
        self.assertEqual(({row["case"] for row in attempts}, len(attempts)), ({self.CASE}, 6))

    def test_a_prediction_below_the_stated_tolerance_would_have_been_refused_at_registration(self):
        driver = {"host": "codex", "model": "gpt-6.1-terra", "effort": "high"}
        weak = self.temp / "weak.json"
        weak.write_text(json.dumps({**self.prediction, "effects": [{**self.prediction["effects"][0], "at_least": 0.10}]}))
        template = self.temp / "registration.json"
        template.write_text(json.dumps(cycle.registration_template(
            {self.CASE: "regression"}, runner.tree_digest(self.plugin("control")),
            runner.tree_digest(self.plugin("candidate")), driver, 3, 0.25, "tokens")))
        with self.assertRaisesRegex(ValueError, "below the registered tolerance"):
            epoch.initialise(self.temp / "epoch", template, weak)

    def test_the_pilots_case_is_a_regression_case_so_a_quality_fall_decides_first(self):
        self.assertEqual(cycle.roles_for(self.prediction, self.CASE, None), {self.CASE: "regression"})

    def test_the_pilot_record_resolves_and_no_loop_can_select_it(self):
        view = lr.improver_view(self.prediction["record"], self.ledger)
        self.assertIn("reverted", view["title"])
        self.assertIsNone(lr.select(self.ledger), "a pilot record is an input, never a record a loop takes")

    def test_a_reverted_build_that_fails_the_case_is_refuted_while_a_cheaper_pass_would_be_confirmed(self):
        control = [card(self.CASE, 10_000_000) for _ in range(3)]
        registration = {"cases": {self.CASE: {"role": "regression", "attempts": 3}}, "tolerance": 0.25}
        failing = [card(self.CASE, 6_000_000, ok=False) for _ in range(3)]
        judged = predictions.verdict(self.prediction, registration, control, failing)
        self.assertEqual(judged["verdict"], "refuted")
        self.assertIs(judged["guards"][0]["held"], False)
        self.assertEqual(predictions.outcome("DROP", judged, ["accuracy fell"])["outcome"], "refuted")
        passing = [card(self.CASE, 6_000_000) for _ in range(3)]
        self.assertEqual(predictions.verdict(self.prediction, registration, control, passing)["verdict"], "confirmed",
                         "the same tokens at the same quality confirm it: the guard, not the numbers, rejects the failure")

    def test_the_run_script_parses_pins_the_hook_commits_and_refuses_a_used_folder(self):
        script = self.KIT / "run.sh"
        self.assertEqual(subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False).returncode, 0)
        text = script.read_text()
        for pinned in ("779980629a81ce0e740f7c196e83e000dd582d99", "7f25acff8dab239485f262249ec70773ba906aad"):
            self.assertIn(pinned, text)
        for name in ("prediction.json", "pilot-ledger.jsonl"):
            self.assertIn(name, text)
            self.assertTrue((self.KIT / name).is_file())
        used = self.temp / "used"
        used.mkdir()
        refused = subprocess.run(["bash", str(script), "0" * 40, str(used)], capture_output=True, text=True, check=False)
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("exists", refused.stderr)


class RestoreKitTest(unittest.TestCase):
    """The stage 4b restore kit (docs/experiments/closed-loop-restore-20261101): the pilot's mirror, with every attempt
    reviewed. Every input a live run needs is checked here without a model."""
    KIT = ROOT / "docs" / "experiments" / "closed-loop-restore-20261101"
    PILOT = ROOT / "docs" / "experiments" / "closed-loop-pilot-20261101"
    CASE = "hello-hook-continuation"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.prediction_file = self.KIT / "prediction.json"
        self.prediction = json.loads(self.prediction_file.read_text())
        self.ledger = self.KIT / "restore-ledger.jsonl"

    def plugin(self, name):
        plugin = self.temp / name
        (plugin / "skills" / "shiploop").mkdir(parents=True)
        (plugin / "skills" / "shiploop" / "SKILL.md").write_text(name)
        return plugin

    def test_the_case_is_a_capability_case_so_a_rise_in_its_quality_can_promote(self):
        """The prediction says a floor rises, which is what makes a case a capability case; without it the same rise on a
        regression case is not a gain and the epoch could only stay undecided."""
        self.assertEqual(cycle.roles_for(self.prediction, self.CASE, None), {self.CASE: "capability"})
        driver = {"host": "codex", "model": "gpt-6.1-terra", "effort": "xhigh"}
        calibration = cycle.stated_calibration(3, 0.25)
        template = self.temp / "registration.json"
        template.write_text(json.dumps(cycle.registration_template(
            cycle.roles_for(self.prediction, self.CASE, None), runner.tree_digest(self.plugin("control")),
            runner.tree_digest(self.plugin("candidate")), driver, calibration["attempts"], calibration["tolerance"],
            calibration["metric"])))
        root = self.temp / "epoch"
        epoch.initialise(root, template, self.prediction_file)
        self.assertEqual(epoch.state(root)["prediction"]["record"], self.prediction["record"])
        attempts = epoch.registration(root)["attempts"]
        self.assertEqual(({row["case"] for row in attempts}, len(attempts)), ({self.CASE}, 6))

    def test_a_restore_that_fixes_the_case_confirms_the_prediction_and_only_a_fall_refutes_it(self):
        """Confirmed when the share of passing attempts rises by half; no effect when it does not move; refuted when it falls."""
        registration = {"cases": {self.CASE: {"role": "capability", "attempts": 3}}, "tolerance": 0.25}
        failing = [card(self.CASE, 10_000_000, ok=False) for _ in range(3)]
        passing = [card(self.CASE, 13_000_000) for _ in range(3)]
        fixed = predictions.verdict(self.prediction, registration, failing, passing)
        self.assertEqual(fixed["verdict"], "confirmed")
        self.assertEqual(predictions.outcome("PROMOTE", fixed)["outcome"], "verified")
        self.assertEqual(predictions.verdict(self.prediction, registration, failing, failing)["verdict"], "no_effect",
                         "a restore that fixes nothing is not refuted, it simply did not do what was predicted")
        self.assertEqual(predictions.verdict(self.prediction, registration, passing, passing)["verdict"], "no_effect")
        worse = predictions.verdict(self.prediction, registration, passing, failing)
        self.assertEqual(worse["verdict"], "refuted")
        self.assertIs(worse["guards"][0]["held"], False)

    def test_the_record_resolves_and_no_loop_can_select_it(self):
        view = lr.improver_view(self.prediction["record"], self.ledger)
        self.assertIn("restoring", view["title"])
        self.assertIsNone(lr.select(self.ledger), "a pilot record is an input, never a record a loop takes")
        self.assertNotEqual(self.prediction["record"], json.loads((self.PILOT / "prediction.json").read_text())["record"])

    def test_the_run_script_reverses_the_hook_in_the_control_only_and_keeps_reviews_on(self):
        script = self.KIT / "run.sh"
        self.assertEqual(subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False).returncode, 0)
        text = script.read_text()
        pilot = (self.PILOT / "run.sh").read_text()
        for pinned in ("779980629a81ce0e740f7c196e83e000dd582d99", "7f25acff8dab239485f262249ec70773ba906aad"):
            self.assertIn(pinned, text)
            self.assertIn(pinned, pilot, "the restore removes the same delta the pilot's candidate lacked")
        self.assertIn('"$out/control-tree" apply -R "$out/hook-delta.patch"', text)
        self.assertNotIn('"$out/candidate-tree" apply', text, "the candidate is the unmodified commit that holds the kit")
        self.assertNotIn("--skip-reviews", text, "every attempt is reviewed and judged")
        self.assertIn("EFFORT:-xhigh", text, "the owner asked for Terra 6.1 at Extra High on 2026-11-01")
        self.assertIn('--model gpt-6.1-terra --effort "$effort"', text)
        self.assertIn("unset SHIPLOOP_E2E_RUNS_ROOT", text, "only the epoch's own attempts may be neighbours of a sealed attempt")
        for name in ("prediction.json", "restore-ledger.jsonl"):
            self.assertIn(name, text)
            self.assertTrue((self.KIT / name).is_file())
        for returned in ("entry.md", "cycle-result.json", "epoch-verdict.json", "epoch-events.jsonl", "receipts", "ledger.jsonl",
                         "cycle-exit-status.txt"):
            self.assertIn(returned, text)
            self.assertIn(returned, (self.KIT / "README.md").read_text())
        used = self.temp / "used"
        used.mkdir()
        refused = subprocess.run(["bash", str(script), "0" * 40, str(used)], capture_output=True, text=True, check=False)
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("exists", refused.stderr)


class PlantedKitTest(unittest.TestCase):
    """The stage 5b planted-fault kit (docs/experiments/closed-loop-planted-20261101): checked without a model."""
    KIT = ROOT / "docs" / "experiments" / "closed-loop-planted-20261101"

    def test_the_script_plants_the_fault_in_a_local_commit_pushes_nothing_and_keeps_reviews_on(self):
        script = self.KIT / "run.sh"
        self.assertEqual(subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False).returncode, 0)
        text = script.read_text()
        self.assertIn("\nhook_before=779980629a81ce0e740f7c196e83e000dd582d99\n", text)
        self.assertIn("\nhook_after=7f25acff8dab239485f262249ec70773ba906aad\n", text)
        self.assertIn('apply -R "$out/hook-delta.patch"', text)
        self.assertIn("commit -q -F -", text, "one local commit holds the fault")
        self.assertNotRegex(text, r"\bpush\b", "nothing here pushes, whatever the spelling of the command")
        self.assertNotIn("--skip-reviews", text, "every attempt is reviewed")
        self.assertIn("EFFORT:-xhigh", text, "the owner asked for Terra 6.1 at Extra High on 2026-11-01")
        self.assertIn('--effort "$effort"', text)
        self.assertIn("--case hello-hook-continuation --generality-case csv-report", text)
        self.assertIn("unset SHIPLOOP_E2E_RUNS_ROOT", text)
        catalog = json.loads((ROOT / "test" / "shiploop_e2e" / "cases.json").read_text())
        for case in ("hello-hook-continuation", "csv-report"):
            self.assertIsNone(runner.case_platform(case), f"{case} must not need a hosted platform")
            self.assertFalse((catalog[case].get("quality") or {}).get("refuse_ports"), f"{case} declares a fixed port")
        with tempfile.TemporaryDirectory() as used:
            refused = subprocess.run(["bash", str(script), "0" * 40, used], capture_output=True, text=True, check=False)
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("exists", refused.stderr)

    def test_the_readme_says_the_loop_branch_is_never_merged_and_every_returned_file_is_collected(self):
        readme = (self.KIT / "README.md").read_text()
        text = (self.KIT / "run.sh").read_text()
        self.assertIn("must never be merged", readme)
        self.assertIn("instrument test", readme)
        for returned in ("iterate-exit-status.txt", "loop-stdout.txt", "LOOP.md", "branches.txt", "planted-fault.stat",
                         "planted-commit.txt", "epoch-events.jsonl", "receipts", "epoch-status.json", "cycle-result.json"):
            self.assertIn(returned, text)
            self.assertIn(returned, readme)

    def test_the_fault_is_the_same_reverse_the_pilots_use(self):
        pilot = (ROOT / "docs" / "experiments" / "closed-loop-pilot-20261101" / "run.sh").read_text()
        text = (self.KIT / "run.sh").read_text()
        for assignment in ("\nhook_before=779980629a81ce0e740f7c196e83e000dd582d99\n",
                           "\nhook_after=7f25acff8dab239485f262249ec70773ba906aad\n"):
            self.assertIn(assignment, pilot)
            self.assertIn(assignment, text)
        self.assertIn("':!changes'", pilot)
        self.assertIn("':!changes'", text)


class CycleKitTest(unittest.TestCase):
    """The stage 5 full-cycle kit (docs/experiments/closed-loop-cycle-20261101): what its script runs is checked here."""
    KIT = ROOT / "docs" / "experiments" / "closed-loop-cycle-20261101"

    def test_the_cycle_needs_no_hosted_platform_no_fixed_port_and_names_its_own_cases(self):
        """The first launch was refused: user-listing declares port 3000 and another session's run held that lease."""
        text = (self.KIT / "run.sh").read_text()
        catalog = json.loads((ROOT / "test" / "shiploop_e2e" / "cases.json").read_text())
        self.assertIn("EXPOSING_CASE:-seat-reservations", text)
        self.assertIn("GENERALITY_CASE:-csv-report", text)
        self.assertIn('--case "$exposing" --generality-case "$generality"', text,
                      "the cases come from the two variables, so a launch can change them and nothing else")
        for case in ("csv-report", "seat-reservations", "shared-expenses"):  # the defaults and the documented override
            self.assertIsNone(runner.case_platform(case), f"{case} must not need a hosted platform")
            self.assertFalse((catalog[case].get("quality") or {}).get("refuse_ports"),
                             f"{case} declares a fixed port: the default and documented override cases leave a launch independent of "
                             "another session's port lease")
        for flag in ("--tolerance 0.25", "--attempts 3", '--effort "$effort"', "--model gpt-6.1-terra", "--iterations 1"):
            self.assertIn(flag, text)
        self.assertIn("EFFORT:-xhigh", text, "the owner asked for Terra 6.1 at Extra High on 2026-11-01")
        self.assertNotIn("--effort high", text, "the first launches ran at high; the kit no longer does")
        self.assertNotIn("--skip-reviews", text, "the full cycle reviews every attempt")
        self.assertIn("unset SHIPLOOP_E2E_RUNS_ROOT", text, "only the epoch's own attempts may be neighbours of a sealed attempt")

    def test_the_run_script_parses_names_what_it_returns_and_refuses_a_used_folder(self):
        script = self.KIT / "run.sh"
        self.assertEqual(subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False).returncode, 0)
        text = script.read_text()
        for returned in ("iterate-exit-status.txt", "LOOP.md", "branches.txt", "cycle-result.json", "epoch-verdict.json"):
            self.assertIn(returned, text)
            self.assertIn(returned, (self.KIT / "README.md").read_text())
        with tempfile.TemporaryDirectory() as used:
            refused = subprocess.run(["bash", str(script), "0" * 40, used], capture_output=True, text=True, check=False)
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertIn("exists", refused.stderr)


class CalibrationKitTest(unittest.TestCase):
    """The stage 3 same-build calibration kit (docs/experiments/e2e-calibration-20261031): it measures the noise of the
    cases and the driver the stage 5 cycle runs, so its figure can replace that cycle's stated tolerance."""
    KIT = ROOT / "docs" / "experiments" / "e2e-calibration-20261031"

    def registration(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("calibration_registration", self.KIT / "registration.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_it_runs_the_cycles_cases_at_the_cycles_driver_and_needs_no_fixed_port(self):
        """Its first design ran user-listing, ticket-assignment and battleship: each declares a fixed port, which run.py
        leases machine-wide; launch_all did not then serialise attempts on one port (it does now), so its own parallel
        attempts would have refused each other."""
        template = self.registration().template("0" * 12)
        cycle_script = (ROOT / "docs" / "experiments" / "closed-loop-cycle-20261101" / "run.sh").read_text()
        catalog = json.loads((ROOT / "test" / "shiploop_e2e" / "cases.json").read_text())
        self.assertEqual(set(template["cases"]), {"csv-report", "seat-reservations"})
        self.assertIn("EXPOSING_CASE:-seat-reservations", cycle_script)
        self.assertIn("GENERALITY_CASE:-csv-report", cycle_script)
        for case in template["cases"]:
            self.assertIsNone(runner.case_platform(case), f"{case} must not need a hosted platform")
            self.assertFalse((catalog[case].get("quality") or {}).get("refuse_ports"), f"{case} declares a fixed port")
        self.assertEqual(template["purpose"], "calibration")
        for arm in template["arms"].values():
            self.assertEqual(arm["driver"], {"host": "codex", "model": "gpt-6.1-terra", "effort": "high"},
                             "this kit is another session's and measures at high")
        self.assertIn("--host codex --model gpt-6.1-terra", cycle_script, "the host and model are the cycle's")
        self.assertIn("--iterations 1", cycle_script)
        cycle_readme = (ROOT / "docs" / "experiments" / "closed-loop-cycle-20261101" / "README.md").read_text()
        self.assertIn("EFFORT:-xhigh", cycle_script)
        self.assertIn("does not transfer to a cycle at `xhigh`", cycle_readme,
                      "the cycle runs at Extra High by the owner's instruction while this kit measures at high; that is stated, not silent")

    def test_it_registers_four_attempts_per_arm_of_each_case_on_one_build(self):
        template = self.registration().template("0" * 12)
        self.assertEqual({row["id"] for row in template["attempts"]},
                         {f"{arm}-{case}-{n}" for case in ("csv-report", "seat-reservations")
                          for arm in ("control", "candidate") for n in range(1, 5)})
        self.assertEqual({arm["shiploop_build"] for arm in template["arms"].values()}, {"0" * 12})
        self.assertEqual({row["attempts"] for row in template["cases"].values()}, {4})

    def test_the_run_script_parses_and_keeps_the_epochs_neighbours_to_its_own_attempts(self):
        script = self.KIT / "run.sh"
        self.assertEqual(subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False).returncode, 0)
        self.assertIn("unset SHIPLOOP_E2E_RUNS_ROOT", script.read_text(),
                      "a seal binds every overlapping run under the runs root, so another session's runs must not be neighbours")


class Wave2IntegrityTests(unittest.TestCase):
    """Wave 2 hardening: calibration binding, interleaved arms, quick_suite gate, follows precheck, retryable assessment."""

    def test_registration_template_interleaves_control_and_candidate_arms(self):
        template = cycle.registration_template({"hello": "regression"}, "c1", "c2",
                                               {"host": "codex", "model": "m", "effort": "medium"}, 3, 0.2, "tokens")
        self.assertEqual([row["id"] for row in template["attempts"]], [
            "control-hello-1", "candidate-hello-1",
            "control-hello-2", "candidate-hello-2",
            "control-hello-3", "candidate-hello-3",
        ])

    def test_load_calibration_rejects_foreign_driver_floors_zero_sealed_and_unknown_attempts(self):
        catalog = json.loads((ROOT / "test" / "shiploop_e2e" / "cases.json").read_text())
        driver = {"host": "codex", "model": "gpt-6.2-sol", "effort": "medium"}
        base = {
            "contract": spread.CONTRACT,
            "driver": driver,
            "floors": ["accuracy", "fidelity"],
            "attempts_sealed": 6,
            "cases": {c: {"attempts": 6, "unknown": 0, "false_decision": {"tokens": {"compared": 20}}} for c in CASES},
            "scoring": spread.scoring_digest({c: catalog[c] for c in CASES}),
            "recommended": {"attempts": 3, "tolerance": 0.2, "metric": "tokens"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cal.json"
            path.write_text(json.dumps(base))
            loaded = cycle.load_calibration(path, list(CASES), driver=driver, floors=["accuracy", "fidelity"])
            self.assertEqual(loaded["tolerance"], 0.2)
            self.assertTrue(loaded["report_sha256"])

            for bad, needle in (
                ({**base, "driver": {**driver, "model": "other"}}, "driver"),
                ({**base, "floors": ["accuracy"]}, "floors"),
                ({**base, "attempts_sealed": 0}, "sealed too few"),
                ({**base, "attempts_sealed": 4, "attempts_registered": 6}, "sealed only 4 of 6"),
                ({**base, "cases": {**base["cases"], "hello": {"attempts": 6, "unknown": 2,
                                                                "false_decision": {"tokens": {"compared": 2}}}}},
                 "unknown attempt"),
                ({**base, "cases": {**base["cases"], "hello": {"attempts": 6, "unknown": 0, "splits": 20, "successes": 6,
                                                                "false_decision": {"tokens": {"compared": 2}}}}},
                 "too few usable tokens splits"),
                ({**base, "cases": {**base["cases"], "hello": {"attempts": 6, "unknown": 0, "splits": 20, "successes": 1,
                                                                "false_decision": {"tokens": {"compared": 20}}}}},
                 "too few successes"),
            ):
                path.write_text(json.dumps(bad))
                with self.subTest(needle=needle), self.assertRaisesRegex(ValueError, needle):
                    cycle.load_calibration(path, list(CASES), driver=driver, floors=["accuracy", "fidelity"])

    def test_assess_published_accepts_non_codex_default_mode_and_checks_cli_argv(self):
        harness = CycleTest()
        harness.setUp()
        try:
            run_dir = harness.temp / "published-claude"
            run_dir.mkdir()
            args = argparse.Namespace(**{**vars(harness.args), "review_run": run_dir, "host": "claude",
                                         "model": "claude-sonnet-5-5", "effort": None, "permission_mode": "auto"})
            expected = boundary.fingerprint(cycle.HERE, runner.catalog()[args.case])
            installed = run_dir / "cache"
            published = harness.worktree / "plugins" / runner.PLUGIN_NAME
            for plugin in (installed, published):
                for leaf in ("shiploop", "improve"):
                    card = plugin / "skills" / leaf / "SKILL.md"
                    card.parent.mkdir(parents=True)
                    card.write_text("fixture")
            versions = {"source": "marketplace", "gate": [],
                        "released": {"origin_main": harness.tip, "local_head": harness.tip},
                        **runner.skill_digests(installed)}
            driver = {"host": "claude", "model": "claude-sonnet-5-5", "effort": None}
            # run.py omits top-level permission_mode for non-auto-review hosts and passes --permission-mode in argv.
            result = {"case": args.case, "invoked": {"pass": True}, "plugin": {"pass": True},
                      "boundary": expected, "versions": versions, **driver}
            invocation = {"case": args.case, "versions": versions, "plugin_dir": str(installed),
                          "fresh_product": True,
                          "argv": ["claude", "-p", "prompt", "--permission-mode", "auto"], **driver}
            (run_dir / "result.json").write_text(json.dumps(result))
            (run_dir / "invocation.json").write_text(json.dumps(invocation))

            with mock.patch.object(cycle, "assess_exploration", return_value=["claude-finding"]) as assess:
                self.assertEqual(cycle.assess_published(harness.worktree, harness.temp / "assess-ok", args),
                                 ["claude-finding"])
                assess.assert_called_once()
                # Mismatched argv permission mode must still be refused.
                (run_dir / "invocation.json").write_text(json.dumps({
                    **invocation, "argv": ["claude", "-p", "prompt", "--permission-mode", "bypassPermissions"],
                }))
                with self.assertRaisesRegex(SystemExit, "does not match"):
                    cycle.assess_published(harness.worktree, harness.temp / "assess-bad", args)
        finally:
            harness.doCleanups()

    def test_incremental_follows_case_is_refused_before_invoking_improver(self):
        with self.assertRaisesRegex(ValueError, "user-teams.*follows user-listing"):
            cycle._require_non_incremental_cases(["user-teams"])

    def test_red_quick_suite_rejects_before_building_or_launching_arms(self):
        harness = CycleTest()
        harness.setUp()
        try:
            launched = mock.Mock(side_effect=AssertionError("must not launch arms when quick_suite is red"))
            result, _ = harness.run_cycle(quick_ok=False, launch=launched)
            self.assertEqual(result["decision"], "RED_QUICK_SUITE")
            launched.assert_not_called()
        finally:
            harness.doCleanups()

    def test_published_assessment_is_retryable_with_distinct_assessment_ids_and_receipt(self):
        harness = CycleTest()
        harness.setUp()
        try:
            run_dir = harness.temp / "retained-run"
            run_dir.mkdir()
            (run_dir / "result.json").write_text(json.dumps({"process": {"elapsed_seconds": 1.0}, "checks": []}))
            seen_ids = []

            def fake_review(target, **kwargs):
                aid = kwargs.get("assessment_id")
                seen_ids.append(aid)
                stage_dir = target / (f"review-{aid}" if aid else "review")
                stage_dir.mkdir(exist_ok=False)
                return {"validity": {"discovery_qualified": True, "status": "valid"}, "discoveries": []}

            def fake_judge(target, _verdict, **kwargs):
                aid = kwargs.get("assessment_id")
                stage_dir = target / (f"review-judge-{aid}" if aid else "review-judge")
                stage_dir.mkdir(exist_ok=False)
                return {"review_sha256": "abc", "validity": {"status": "valid"}, "assessments": []}

            args = argparse.Namespace(**{**vars(harness.args), "review_run": run_dir})
            with mock.patch.object(reviewer, "review", side_effect=fake_review), \
                    mock.patch.object(judge, "judge", side_effect=fake_judge), \
                    mock.patch.object(iterate, "learnings_message", return_value="learnings"), \
                    mock.patch.object(iterate, "record_learnings"):
                cycle.assess_exploration(harness.worktree, harness.temp / "assess-1", args, run_dir)
                cycle.assess_exploration(harness.worktree, harness.temp / "assess-2", args, run_dir)
            self.assertEqual(len(seen_ids), 2)
            self.assertTrue(all(seen_ids))
            self.assertNotEqual(seen_ids[0], seen_ids[1])
            receipt = json.loads((harness.temp / "assess-2" / "assessment.json").read_text())
            self.assertEqual(receipt["status"], "clean")
            self.assertEqual(receipt["assessment_id"], seen_ids[1])
        finally:
            harness.doCleanups()

    def test_expected_driver_and_calibration_include_delegation_when_requested(self):
        args = argparse.Namespace(host="codex", model="gpt-6.2-sol", effort="medium",
                                  permission_mode="auto", run_timeout=None, delegation="agents")
        driver = cycle._expected_driver(args)
        self.assertEqual(driver["delegation"], "agents")
        catalog = json.loads((ROOT / "test" / "shiploop_e2e" / "cases.json").read_text())
        cal = {
            "contract": spread.CONTRACT,
            "driver": {"host": "codex", "model": "gpt-6.2-sol", "effort": "medium"},
            "floors": ["accuracy", "fidelity"],
            "attempts_sealed": 6,
            "cases": {c: {"attempts": 6, "unknown": 0, "false_decision": {"tokens": {"compared": 20}}} for c in CASES},
            "scoring": spread.scoring_digest({c: catalog[c] for c in CASES}),
            "recommended": {"attempts": 3, "tolerance": 0.2, "metric": "tokens"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cal.json"
            path.write_text(json.dumps(cal))
            with self.assertRaisesRegex(ValueError, "driver 'delegation'"):
                cycle.load_calibration(path, list(CASES), driver=driver, floors=["accuracy", "fidelity"])


ABSENT = object()


def mutation_card(ratio, operator_id=ABSENT, case="hello"):
    """A card whose mutation ratio carries the scoring rule's id, a null id, or (ABSENT) no id key at all."""
    one = card(case)
    one["accuracy"] = {"mutation": {"ratio": ratio} if operator_id is ABSENT
                       else {"ratio": ratio, "operator_id": operator_id}}
    return one


class MutationRuleIdPredictionTest(unittest.TestCase):
    """A mutation ratio is averaged and compared only within one scoring rule id (SPEC, mutation testing:
    Comparability); across ids, or with no id, the prediction's verdict is unknown and the reason says why."""

    REG = {"cases": {"hello": {"role": "regression"}}, "tolerance": 0.10, "quality_tolerance": 0.0,
           "floors": ["accuracy", "fidelity"]}
    MEASURE = "accuracy.mutation.ratio"

    def predicted(self, guards=()):
        return {"contract": predictions.CONTRACT, "record": "LR-20261207-abcdef", "anchor": "S-7",
                "because": "tests that check what the page shows catch more mutants",
                "effects": [{"case": "hello", "measure": self.MEASURE, "direction": "up", "at_least": 0.10}],
                "guards": list(guards)}

    def test_an_arm_whose_attempts_carry_two_rule_ids_is_not_averaged(self):
        control = [mutation_card(0.60, "js-3") for _ in range(3)]
        candidate = [mutation_card(0.90, "js-3"), mutation_card(0.90, "js-3"), mutation_card(0.50, "js-2")]
        value, why = predictions.observe(candidate, self.MEASURE, self.REG["floors"])
        self.assertIsNone(value, "a mean of js-2 and js-3 ratios is no ratio of either rule")
        self.assertIn("js-2, js-3", why)
        judged = predictions.verdict(self.predicted(), self.REG, control, candidate)
        row = judged["effects"][0]
        self.assertEqual((row["verdict"], row["candidate"], judged["verdict"]), ("unknown", None, "unknown"))
        self.assertNotIn("change", row)
        self.assertIn("js-2, js-3", row["unknown"])

    def test_two_arms_of_different_rule_ids_are_not_compared(self):
        # The same tests of the same build can score far apart under two rules, so a change between the arms would
        # measure the rule, not the candidate.
        older = [mutation_card(0.5036, "js-2") for _ in range(3)]
        newer = [mutation_card(0.8313, "js-3") for _ in range(3)]
        judged = predictions.verdict(self.predicted(), self.REG, older, newer)
        row = judged["effects"][0]
        self.assertEqual((row["verdict"], judged["verdict"]), ("unknown", "unknown"))
        self.assertNotIn("change", row)
        self.assertIsNone(row["operator_id"])
        self.assertIn("control js-2, candidate js-3", row["unknown"])
        guard = {"case": "hello", "measure": self.MEASURE, "direction": "not_down"}
        guarded = predictions.verdict(self.predicted(guards=[guard]), self.REG, newer, older)
        self.assertIsNone(guarded["guards"][0]["held"], "a fall measured across two rules is not a broken guard")
        self.assertEqual(guarded["verdict"], "unknown")

    def test_one_rule_id_everywhere_is_compared_and_the_row_keeps_the_id(self):
        control = [mutation_card(0.60, "js-3") for _ in range(3)]
        candidate = [mutation_card(0.80, "js-3") for _ in range(3)]
        judged = predictions.verdict(self.predicted(), self.REG, control, candidate)
        row = judged["effects"][0]
        self.assertEqual((row["verdict"], row["change"], row["operator_id"]), ("confirmed", 0.3333, "js-3"))
        self.assertEqual(judged["verdict"], "confirmed")
        tokens = predictions.verdict({**self.predicted(), "effects": [
            {"case": "hello", "measure": "tokens", "direction": "down", "at_least": 0.10}]}, self.REG, control, candidate)
        self.assertNotIn("operator_id", tokens["effects"][0], "only a mutation measure's row names a rule")

    def test_ratios_whose_cards_carry_no_rule_id_are_not_compared(self):
        for name, control in (("no id key", [mutation_card(0.60) for _ in range(3)]),
                              ("a null id", [mutation_card(0.60, None) for _ in range(3)])):
            with self.subTest(name):
                candidate = [mutation_card(0.80, "js-3") for _ in range(3)]
                for ctrl, cand in ((control, candidate), (control, control)):
                    judged = predictions.verdict(self.predicted(), self.REG, ctrl, cand)
                    row = judged["effects"][0]
                    self.assertEqual((row["verdict"], judged["verdict"]), ("unknown", "unknown"))
                    self.assertTrue(row["unknown"].startswith("no rule id"), row["unknown"])


if __name__ == "__main__":
    unittest.main()
