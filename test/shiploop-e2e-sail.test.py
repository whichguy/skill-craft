#!/usr/bin/env python3
"""Hermetic unit and integration tests for Sail the ShipLoop (sail.py and sail_lib/)."""
from __future__ import annotations

import argparse
import contextlib
from contextlib import redirect_stderr, redirect_stdout
import functools
import io
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "test" / "shiploop_e2e"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import hosts  # noqa: E402
import iterate  # noqa: E402
import judge  # noqa: E402
import ladder  # noqa: E402
import learning_records  # noqa: E402
import review as review_module  # noqa: E402
from sail_lib import delivery, dossier as dossier_mod, fixer, git_ops, holistic, hub, report, triage, voyage, voyages  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=git_ops.clean_git_env(),
        stdin=subprocess.DEVNULL,
    ).stdout.strip()


def _init_temp_repo(base: Path, *, with_remote: bool = False) -> tuple[Path, Path | None]:
    repo = base / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Sail Test")
    _git(repo, "config", "user.email", "sail-test@example.invalid")

    (repo / ".gitignore").write_text(".worktrees/\n__pycache__/\n*.pyc\n", encoding="utf-8")
    (repo / "skills" / "shiploop").mkdir(parents=True)
    (repo / "skills" / "shiploop" / "SKILL.md").write_text(
        "---\nname: shiploop\nversion: 1.0.0\n---\n# ShipLoop\n", encoding="utf-8"
    )
    e2e = repo / "test" / "shiploop_e2e"
    (e2e / "checks").mkdir(parents=True)
    (e2e / "checks" / "held_out.py").write_text("SECRET_ORACLE = 1\n", encoding="utf-8")
    (e2e / "LEARNINGS.md").write_text("# Learnings\n", encoding="utf-8")
    (e2e / "learning-records.jsonl").write_text("", encoding="utf-8")
    (e2e / "cases.json").write_text(
        json.dumps({
            "hello": {"style": "smoke", "prompt": "say hi", "checks": ["true"]},
            "csv-report": {"style": "cli-files", "prompt": "csv", "checks": ["true"]},
            "battleship": {
                "style": "web-service",
                "prompt": "ship",
                "checks": ["true"],
                "quality": {"acceptance": {"module": "held_out"}},
            },
        }, indent=2) + "\n",
        encoding="utf-8",
    )
    (repo / "test" / "run-all.sh").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    (repo / "test" / "run-all.sh").chmod(0o755)
    (repo / "scripts").mkdir()
    (repo / "scripts" / "check-release-boundary.py").write_text("print('ok')\n", encoding="utf-8")
    (repo / "scripts" / "sync-plugin-views.sh").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    (repo / "scripts" / "sync-plugin-views.sh").chmod(0o755)
    (repo / "scripts" / "release.py").write_text("print('released')\n", encoding="utf-8")
    (repo / "scripts" / "release-push.py").write_text("print('{}')\n", encoding="utf-8")
    (repo / "scripts" / "release-refresh.py").write_text("import sys; sys.exit(0)\n", encoding="utf-8")

    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init repo")

    remote_bare: Path | None = None
    if with_remote:
        remote_bare = base / "remote.git"
        subprocess.run(["git", "init", "--bare", "-b", "main", str(remote_bare)], check=True, capture_output=True)
        _git(repo, "remote", "add", "origin", str(remote_bare))
        _git(repo, "push", "-u", "origin", "main", "-q")
    return repo, remote_bare


def _make_v2_review(discoveries: list[dict], *, outcome: str = "Delivered cleanly.") -> dict:
    rev = {
        "outcome": outcome,
        "version": 2,
        "learnings": [],
        "missing_considerations": [],
        "optimizations": [],
        "discoveries": discoveries,
        "harness": {
            "learning_retention": {"answer": "ok", "proposals": []},
            "further_learning": {"answer": "ok", "proposals": []},
            "evaluation_criteria": {"answer": "ok", "proposals": []},
        },
    }
    rev["validity"] = review_module.validity(rev, {"status": "exited", "returncode": 0})
    return rev


def _make_verdict(rev: dict, assessments: list[dict]) -> dict:
    ident = judge.review_sha256(Path("."), rev)
    proc = {"status": "exited", "returncode": 0, "elapsed_seconds": 1.0}
    parsed = {"review_sha256": ident, "assessments": assessments}
    val = judge.validity(parsed, proc, rev, ident)
    return {
        "review_sha256": ident,
        "assessments": assessments,
        "process": proc,
        "validity": val,
    }


class _Killed(BaseException):
    """Stands for SIGKILL in a test: it is raised past every handler, and the test undoes the save `finally` made."""


def _sample_args(**overrides) -> argparse.Namespace:
    defaults = dict(
        voyage=None,
        suite=None,
        cases=None,
        list_voyages=False,
        include_hosted=[],
        output=None,
        resume=False,
        source="checkout",
        open_browser=False,
        keep_viewer=False,
        verify_auto_hub_gate=False,
        max_cycles_per_rung=100,
        max_total_fixes=500,
        strict=False,
        calibration=None,
        attempts=None,
        tolerance=None,
        generality_case=None,
        autopilot=False,
        host=None,  # Sail's own subject: an Antigravity one alone would share the judge's default host and model
        model=None,
        effort=None,
        reviewer_host=None,
        reviewer_model=None,
        reviewer_effort=None,
        judge_host=None,
        judge_model=None,
        judge_effort=None,
        improver_host=None,
        improver_model=None,
        improver_effort=None,
        permission_mode="auto",
        delegation=None,
        planning_review=None,
        run_max_turns=None,
        improve_max_turns=None,
        max_budget_usd=None,
        timeout=None,
        idle_timeout=None,
        improve_timeout=2700,
        quiet=True,
        antigravity_bin="agy",
        grok_bin="grok",
        claude_bin="claude",
        codex_bin="codex",
    )
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


class VoyagePlanTests(unittest.TestCase):
    def test_voyage_plan_resolution_and_validation(self) -> None:
        default_plan = voyages.resolve_voyage_plan()
        self.assertEqual(default_plan["voyage"], "voyage")
        self.assertEqual(
            [r["case"] for r in default_plan["rungs"]],
            ["hello", "battleship", "checkers"],
        )
        self.assertTrue(default_plan["rungs"][0]["verify_auto_hub"])
        self.assertEqual(default_plan["rungs"][0]["role"], "gate")

        cb_plan = voyages.resolve_voyage_plan(voyage_name="cloudybot-voyage")
        self.assertEqual(
            [r["case"] for r in cb_plan["rungs"]],
            ["hello", "battleship", "checkers", "cloudybot"],
        )
        self.assertEqual(cb_plan["rungs"][-1]["role"], "hosted")
        self.assertTrue(cb_plan["rungs"][-1]["platform"])

        dedup_cb = voyages.resolve_voyage_plan(voyage_name="cloudybot-voyage", include_hosted=["cloudybot"])
        self.assertEqual([r["case"] for r in dedup_cb["rungs"]], ["hello", "battleship", "checkers", "cloudybot"])

        with self.assertRaisesRegex(ValueError, "cannot implicitly run hosted-platform cases cloudybot"):
            voyages.resolve_voyage_plan(
                voyages={"voyage": {"gate": ["hello"], "cases": ["battleship"], "hosted": ["cloudybot"]}}
            )

        bf_plan = voyages.resolve_voyage_plan(voyage_name="brownfield-voyage")
        self.assertEqual([r["case"] for r in bf_plan["rungs"]], ["hello", "ticket-import", "user-listing", "user-roles"])

        deep_plan = voyages.resolve_voyage_plan(voyage_name="deep-voyage")
        self.assertIn("roundtable-rooms", [r["case"] for r in deep_plan["rungs"]])

        hosted_plan = voyages.resolve_voyage_plan(cases_arg="hello,battleship", include_hosted=["cloudybot"])
        self.assertEqual([r["case"] for r in hosted_plan["rungs"]], ["hello", "battleship", "cloudybot"])
        self.assertEqual(hosted_plan["rungs"][-1]["role"], "hosted")

        with self.assertRaisesRegex(ValueError, "hosted-platform case 'cloudybot'"):
            voyages.resolve_voyage_plan(cases_arg="hello,cloudybot")

        with self.assertRaisesRegex(ValueError, "follows 'user-listing'"):
            voyages.resolve_voyage_plan(cases_arg="user-roles,user-listing")

        with self.assertRaisesRegex(ValueError, "at most one"):
            voyages.resolve_voyage_plan(voyage_name="voyage", cases_arg="hello")

        listed = voyages.format_voyages_list()
        self.assertIn("cloudybot-voyage", listed)
        self.assertIn("hosted: cloudybot", listed)
        self.assertIn("release-ladder", listed)


class HubTests(unittest.TestCase):
    def test_should_auto_open_matrix(self) -> None:
        self.assertEqual(hub.should_auto_open(False, env={}, isatty=True, platform="darwin")[0], False)
        self.assertEqual(hub.should_auto_open(None, env={}, isatty=False, platform="darwin")[0], False)
        self.assertEqual(hub.should_auto_open(True, env={}, isatty=False, platform="darwin")[0], True)
        self.assertEqual(hub.should_auto_open(None, env={"CI": "1"}, isatty=True, platform="darwin")[0], False)
        self.assertEqual(hub.should_auto_open(None, env={"SSH_CONNECTION": "1 2 3 4"}, isatty=True, platform="darwin")[0], False)
        self.assertEqual(hub.should_auto_open(None, env={}, isatty=True, platform="linux")[0], False)
        self.assertEqual(hub.should_auto_open(None, env={"DISPLAY": ":0"}, isatty=True, platform="linux")[0], True)

    def test_start_hub_uses_repo_root_cwd_and_ensure_hub_probes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            cli = repo / "skills" / "shiploop" / "scripts" / "shiploop"
            cli.parent.mkdir(parents=True)
            cli.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            live = tmp_path / "live"
            state_home = tmp_path / ".viewer-state"

            seen_cwd: list[str] = []

            def fake_run(cmd, cwd=None, env=None, **_kwargs):
                seen_cwd.append(cwd)
                (state_home / "viewer.json").write_text(json.dumps({"url": "http://127.0.0.1:43210"}), encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, stdout="http://127.0.0.1:43210/\n", stderr="")

            with mock.patch.object(subprocess, "run", side_effect=fake_run):
                url = hub.start_hub(live, state_home, repo_root=repo)
            self.assertEqual(url, "http://127.0.0.1:43210")
            self.assertEqual(seen_cwd, [str(repo)])

            # Reuse when probe says alive, restart when probe says dead
            reused = hub.ensure_hub(live, state_home, repo_root=repo, probe_fn=lambda _u: True, start_fn=lambda *a, **k: "http://new:1")
            self.assertEqual(reused, "http://127.0.0.1:43210")
            restarted = hub.ensure_hub(live, state_home, repo_root=repo, probe_fn=lambda _u: False, start_fn=lambda *a, **k: "http://new:1")
            self.assertEqual(restarted, "http://new:1")


class TriageTests(unittest.TestCase):
    def _discovery(self, did: str, *, materiality: str, disposition: str, target: str = "shiploop",
                   eligible: bool = True, files: list[str] | None = None, clause: str | None = "S-1",
                   rel: str = "supports") -> dict:
        return {
            "id": did,
            "title": f"Finding {did}",
            "evidence": [{"reference": "result.json", "observation": "obs", "interpretation": "interp"}],
            "mission_anchor": {"clause_id": clause, "relationship": rel, "challenge": "" if clause else "novel"},
            "materiality": materiality,
            "confidence": "high",
            "potential_impact": "impact",
            "alternatives": ["alt"],
            "next_experiment": "check",
            "target": target,
            "files": ["skills/shiploop/SKILL.md"] if files is None else files,
            "proposal": "do fix",
            "implementation_eligible": eligible,
            "proposed_disposition": disposition,
        }

    @staticmethod
    def _dossier(folder: Path, trace_lines: list[str], signals: list[dict] | None = None) -> dict:
        """A dossier whose run has ShipLoop's own trace (`trace.jsonl`) holding `trace_lines`."""
        engine = folder / "engine"
        engine.mkdir(parents=True, exist_ok=True)
        (engine / "trace.jsonl").write_text("".join(line + "\n" for line in trace_lines), encoding="utf-8")
        return {"engine_run_dir": str(engine), "signals": list(signals or []), "hard_invariant_ids": [],
                "required_accounting_ids": []}

    REFUSAL = '{"verb": "check", "exit": 2, "error": "step-plan concern row refused"}'

    def test_a_symptom_is_counted_from_a_dossier_signal_or_shiploops_own_trace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dossier = self._dossier(Path(tmp), [self.REFUSAL, '{"verb": "next", "exit": 0}', self.REFUSAL],
                                    [{"signal_id": "SIG-CONTEXT-SILENT-RESET", "tier": "medium", "count": 3}])
            self.assertEqual(triage.symptom_count({"trace": "concern row refused"}, dossier), (2, None))
            self.assertEqual(triage.symptom_count({"trace": "never printed"}, dossier), (0, None))
            self.assertEqual(triage.symptom_count({"signal": "SIG-CONTEXT-SILENT-RESET"}, dossier), (3, None))
            self.assertEqual(triage.symptom_count({"signal": "SIG-TRUNC-SEVERE"}, dossier), (0, None),
                             "a signal the dossier can raise but did not counts zero")
            for symptom, reason in ((None, "names no symptom"), ({}, "names no symptom"), ({"trace": ""}, "names no symptom"),
                                    ({"signal": "SIG-TRACE-CRASH", "trace": "x"}, "names both"),
                                    ({"signal": "SIG-NO-SUCH"}, "unknown signal SIG-NO-SUCH")):
                with self.subTest(symptom=symptom):
                    count, why = triage.symptom_count(symptom, dossier)
                    self.assertIsNone(count)
                    self.assertIn(reason, why)
            count, why = triage.symptom_count({"trace": "concern"}, {"engine_run_dir": None, "signals": []})
            self.assertIsNone(count)
            self.assertIn("no trace", why)

    def test_three_way_triage_records_minor_findings_and_admits_only_a_counted_material_one(self) -> None:
        # Replaces test_four_way_triage_and_minor_disposition_rule. Given up: TRIVIAL_DIRECT_FIX and admitted_trivial (a
        # supported minor finding on a passing rung started an improver); and a material finding admitted with no count.
        self.assertFalse(hasattr(triage, "TRIVIAL_DIRECT_FIX"))
        self.assertFalse(hasattr(triage, "admitted_trivial"))
        with tempfile.TemporaryDirectory() as tmp:
            dossier = self._dossier(Path(tmp), [self.REFUSAL])

            # 1. CLEAN -> PASS_ADVANCE
            clean_rev = _make_v2_review([])
            t1 = triage.triage_run({"pass": True}, clean_rev, _make_verdict(clean_rev, []), dossier=dossier)
            self.assertEqual(t1["action"], triage.PASS_ADVANCE)

            # 2. A supported minor finding on a passing rung is recorded, and the rung advances; owner and harness kept
            minor_d = self._discovery("D1", materiality="minor", disposition="implement")
            harness_d = self._discovery("D2", materiality="material", disposition="investigate", target="harness", eligible=False, files=[])
            owner_d = self._discovery("D3", materiality="material", disposition="owner_review", eligible=False, files=[], clause=None, rel="novel")
            minor_rev = _make_v2_review([minor_d, harness_d, owner_d])
            minor_verdict = _make_verdict(minor_rev, [
                {"id": "D1", "status": "supported", "reason": "minor polish", "evidence": ["transcript.md"], "disposition": "defer"},
                {"id": "D2", "status": "supported", "reason": "harness", "evidence": ["metrics.json"], "disposition": "investigate"},
                {"id": "D3", "status": "disputed", "reason": "novel", "evidence": ["result.json"], "disposition": "owner_review"},
            ])
            self.assertEqual(minor_verdict["validity"]["status"], "valid")
            t2 = triage.triage_run({"pass": True}, minor_rev, minor_verdict, dossier=dossier)
            self.assertEqual(t2["action"], triage.PASS_ADVANCE)
            self.assertNotIn("trivial", t2)
            self.assertEqual([x["id"] for x in t2["deferred_minor"]], ["D1"])
            self.assertIn("minor", t2["deferred_minor"][0]["reason"])
            self.assertEqual([x["id"] for x in t2["harness"]], ["D2"])
            self.assertEqual([x["id"] for x in t2["owner_challenges"]], ["D3"])
            self.assertEqual([x["id"] for x in t2["disputed"]], ["D3"])

            # 3. A material finding whose symptom counts above zero on this run -> NON_TRIVIAL_REITERATE, with the count
            mat_d = dict(self._discovery("D4", materiality="material", disposition="implement"),
                         symptom={"trace": "concern row refused"})
            mat_rev = _make_v2_review([mat_d, minor_d])
            mat_verdict = _make_verdict(mat_rev, [
                {"id": "D4", "status": "supported", "reason": "material", "evidence": ["result.json"], "disposition": "implement"},
                {"id": "D1", "status": "supported", "reason": "minor", "evidence": ["result.json"], "disposition": "defer"},
            ])
            t3 = triage.triage_run({"pass": False}, mat_rev, mat_verdict, dossier=dossier)
            self.assertEqual(t3["action"], triage.NON_TRIVIAL_REITERATE)
            self.assertEqual([(x["id"], x["symptom_count"]) for x in t3["non_trivial"]], [("D4", 1)])
            self.assertEqual(t3["uncounted"], [])

            # 4. A material finding with no count is recorded with the reason, and starts no fix
            for name, symptom, reason in (("no symptom", None, "names no symptom"),
                                          ("unknown signal", {"signal": "SIG-NO-SUCH"}, "unknown signal"),
                                          ("zero at admission", {"trace": "never printed"}, "counts 0")):
                with self.subTest(name):
                    found = self._discovery("D6", materiality="material", disposition="implement")
                    if symptom is not None:
                        found["symptom"] = symptom
                    rev = _make_v2_review([found])
                    verdict = _make_verdict(rev, [{"id": "D6", "status": "supported", "reason": "material",
                                                   "evidence": ["result.json"], "disposition": "implement"}])
                    passed = triage.triage_run({"pass": True}, rev, verdict, dossier=dossier)
                    self.assertEqual((passed["action"], passed["non_trivial"]), (triage.PASS_ADVANCE, []))
                    self.assertEqual([x["id"] for x in passed["uncounted"]], ["D6"])
                    self.assertIn(reason, passed["uncounted"][0]["reason"])
                    failed = triage.triage_run({"pass": False}, rev, verdict, dossier=dossier)
                    self.assertEqual(failed["action"], triage.HALT_FAILED)

            # 5. HALT_FAILED when failed with 0 admitted fixes (e.g. disputed minor/material)
            disp_rev = _make_v2_review([minor_d])
            disp_verdict = _make_verdict(disp_rev, [
                {"id": "D1", "status": "disputed", "reason": "disputed", "evidence": ["result.json"], "disposition": "defer"},
            ])
            t5 = triage.triage_run({"pass": False}, disp_rev, disp_verdict, dossier=dossier)
            self.assertEqual(t5["action"], triage.HALT_FAILED)


class MockedVoyageFlowTests(unittest.TestCase):
    def _fake_review_export(self, run_dir: Path, run_key: str) -> None:
        exp_dir = run_dir / "review-export"
        exp_dir.mkdir(parents=True, exist_ok=True)
        (exp_dir / "review-export.json").write_text(json.dumps({"docs": {"runs": {run_key: {"ok": True}}}}), encoding="utf-8")

    # A line of ShipLoop's own trace that a fake cycle-1 run holds and later cycles do not, so a fix made after cycle 1
    # reads `gone` on cycle 2. A finding names it as its symptom (`_material_discovery`).
    FAKE_SYMPTOM = "check refused: the fake symptom"

    def _write_fake_run_result(self, rung_dir: Path, case: str, *, passed: bool, invoked: bool = True, plugin: bool = True,
                               trace: list[str] | None = None, status: str = "done") -> None:
        """A finished fake run. Its ShipLoop trace is `trace`, or by default one refusal naming FAKE_SYMPTOM in a cycle-1
        run and nothing after."""
        rung_dir.mkdir(parents=True, exist_ok=True)
        (rung_dir / "work" / ".git").mkdir(parents=True, exist_ok=True)
        engine = rung_dir / "engine"
        engine.mkdir(exist_ok=True)
        if trace is None:
            refusal = json.dumps({"verb": "check", "exit": 2, "error": self.FAKE_SYMPTOM})
            trace = [refusal] if rung_dir.name.endswith("-c1") else []
        (engine / "trace.jsonl").write_text("".join(line + "\n" for line in trace), encoding="utf-8")
        res = {
            "case": case,
            "pass": passed,
            "host": "antigravity",
            "model": "gemini-pro-orchestrator-neon",
            "effort": None,
            "invoked": {"pass": invoked},
            "plugin": {"pass": plugin},
            "process": {"status": "exited", "returncode": 0, "elapsed_seconds": 1.2},
            "shiploop": {"status": status, "stage": "handoff", "report_html": "report.html", "run_dir": str(engine)},
            "cli": {"num_turns": 3, "cost_usd": 0.01},
            "checks": [{"command": "true", "pass": passed}],
        }
        (rung_dir / "result.json").write_text(json.dumps(res), encoding="utf-8")
        self._fake_review_export(rung_dir, f"{case}-key")

    def test_a_minor_finding_on_a_passing_rung_is_recorded_and_starts_no_improver(self) -> None:
        # Replaces test_trivial_advance_and_final_rung_confirmation_smoke. Given up: the trivial direct fix of a minor
        # finding on a passing rung, and the `hello` confirmation smoke that such a fix on the last rung started.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"
            ran_cases: list[str] = []

            def fake_sub(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                rdir = Path(cmd[cmd.index("--output") + 1])
                ran_cases.append(f"{case}:{rdir.name}")
                self._write_fake_run_result(rdir, case, passed=True)
                return 0

            def fake_rev(run_dir, **_kwargs):
                case = json.loads((run_dir / "result.json").read_text())["case"]
                if case in ("csv-report", "battleship"):
                    d = {
                        "id": f"D-{case}",
                        "title": f"Minor fix on {case}",
                        "evidence": [{"reference": "result.json", "observation": "o", "interpretation": "i"}],
                        "mission_anchor": {"clause_id": "S-1", "relationship": "supports", "challenge": ""},
                        "materiality": "minor",
                        "confidence": "high",
                        "potential_impact": "small",
                        "alternatives": ["none"],
                        "next_experiment": "none",
                        "target": "shiploop",
                        "files": ["skills/shiploop/SKILL.md"],
                        "proposal": "tweak wording",
                        "implementation_eligible": True,
                        "proposed_disposition": "implement",
                    }
                    return _make_v2_review([d])
                return _make_v2_review([])

            def fake_judge(_run_dir, rev, **_kwargs):
                ass = [
                    {"id": d["id"], "status": "supported", "reason": "ok", "evidence": ["result.json"], "disposition": "defer"}
                    for d in rev.get("discoveries") or []
                ]
                return _make_verdict(rev, ass)

            fix_calls: list[tuple[str, str]] = []

            def fake_fix(worktree, *, case, mode, **_kwargs):
                fix_calls.append((case, mode))
                (worktree / "skills" / "shiploop" / "SKILL.md").write_text(f"# updated {case}\n", encoding="utf-8")
                _git(worktree, "add", "skills/shiploop/SKILL.md")
                _git(worktree, "commit", "-q", "-m", f"fix: {case}")
                return {"status": "applied", "mode": mode, "commit": _git(worktree, "rev-parse", "--short", "HEAD")}

            delivered = []
            args = _sample_args(cases="hello,csv-report,battleship", output=out, autopilot=True)
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc = voyage.run_voyage(
                    args,
                    repo_root=repo,
                    run_subprocess_fn=fake_sub,
                    review_fn=fake_rev,
                    judge_fn=fake_judge,
                    fix_fn=fake_fix,
                    deliver_fn=lambda **kw: (delivered.append(kw) or {"status": "DELIVERED", "push_succeeded": True, "refresh_succeeded": True}),
                    hub_start_fn=lambda *a, **k: "http://127.0.0.1:44444",
                    hub_stop_fn=lambda *a, **k: True,
                    open_url_fn=lambda *a, **k: (True, ""),
                )
            self.assertEqual(rc, 0)
            # No improver started, so no ShipLoop change waits on a run and no confirmation smoke runs.
            self.assertEqual(ran_cases, ["hello:hello-c1", "csv-report:csv-report-c1", "battleship:battleship-c1"])
            self.assertEqual(fix_calls, [])
            self.assertEqual(len(delivered), 1)
            state = json.loads((out / "voyage-state.json").read_text())
            self.assertEqual(state["status"], "DELIVERED")
            self.assertIsNone(state["confirmation_smoke"])
            self.assertEqual(state["total_fixes"], 0)
            # Each minor finding is in the ledger, deferred with the reason it starts no fix, and in the voyage report.
            ledger = Path(state["worktree"]) / "test" / "shiploop_e2e" / "learning-records.jsonl"
            recorded = {s["title"]: s for s in learning_records.current(ledger).values()}
            for case in ("csv-report", "battleship"):
                self.assertEqual(recorded[f"Minor fix on {case}"]["status"], "deferred")
                self.assertIn("minor", recorded[f"Minor fix on {case}"]["reason"])
            log_md = (out / "voyage-log.md").read_text(encoding="utf-8")
            summary_html = (out / "voyage-summary.html").read_text(encoding="utf-8")
            for case in ("csv-report", "battleship"):
                self.assertIn(f"Minor, recorded: Minor fix on {case}", log_md)
                self.assertIn(f"minor, recorded: Minor fix on {case}", summary_html)

    def test_nontrivial_reiterate_flat_hub_and_unique_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"

            def fake_sub(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                rdir = Path(cmd[cmd.index("--output") + 1])
                passed = rdir.name.endswith("-c2")
                self._write_fake_run_result(rdir, case, passed=passed)
                return 0 if passed else 1

            def fake_rev(run_dir, **_kwargs):
                if run_dir.name.endswith("-c1"):
                    d = {
                        "id": "D-mat",
                        "title": "Material fix needed",
                        "evidence": [{"reference": "result.json", "observation": "o", "interpretation": "i"}],
                        "mission_anchor": {"clause_id": "S-1", "relationship": "supports", "challenge": ""},
                        "materiality": "material",
                        "confidence": "high",
                        "potential_impact": "high",
                        "alternatives": ["none"],
                        "next_experiment": "re-run",
                        "target": "shiploop",
                        "files": ["skills/shiploop/SKILL.md"],
                        "proposal": "fix it",
                        "implementation_eligible": True,
                        "proposed_disposition": "implement",
                        "symptom": {"trace": self.FAKE_SYMPTOM},
                    }
                    return _make_v2_review([d])
                return _make_v2_review([])

            def fake_judge(_run_dir, rev, **_kwargs):
                ass = [
                    {"id": d["id"], "status": "supported", "reason": "ok", "evidence": ["result.json"], "disposition": "implement"}
                    for d in rev.get("discoveries") or []
                ]
                return _make_verdict(rev, ass)

            def fake_fix(worktree, *, stage, mode, **_kwargs):
                stage.mkdir(parents=True, exist_ok=True)
                (stage / "fix-plan.md").write_text("# Plan\nHypothesis\n", encoding="utf-8")
                (worktree / "skills" / "shiploop" / "SKILL.md").write_text("# fixed\n", encoding="utf-8")
                _git(worktree, "add", "skills/shiploop/SKILL.md")
                _git(worktree, "commit", "-q", "-m", "fix: material")
                return {"status": "applied", "mode": mode, "commit": _git(worktree, "rev-parse", "--short", "HEAD")}

            args = _sample_args(cases="hello", output=out)
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc = voyage.run_voyage(
                    args,
                    repo_root=repo,
                    run_subprocess_fn=fake_sub,
                    review_fn=fake_rev,
                    judge_fn=fake_judge,
                    fix_fn=fake_fix,
                    hub_start_fn=lambda *a, **k: "http://127.0.0.1:44444",
                    hub_stop_fn=lambda *a, **k: True,
                    open_url_fn=lambda *a, **k: (True, ""),
                )
            self.assertEqual(rc, 0)
            self.assertTrue((out / "live" / "hello-c1" / "result.json").is_file())
            self.assertTrue((out / "live" / "hello-c2" / "result.json").is_file())
            wt = Path(json.loads((out / "voyage-state.json").read_text())["worktree"])
            ev_files = sorted(p.name for p in (wt / "test" / "shiploop_e2e" / "evidence").glob("*.json"))
            self.assertEqual(len(ev_files), 2)
            self.assertTrue(any("-c1-" in n for n in ev_files))
            self.assertTrue(any("-c2-" in n for n in ev_files))

    def test_red_verification_rollback_pins_ref_and_records_learning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            wt, _branch = git_ops.create_worktree(repo, "redtest")
            pre_sha = _git(wt, "rev-parse", "HEAD")

            rec_id = learning_records.new_id()
            ledger = wt / "test" / "shiploop_e2e" / "learning-records.jsonl"
            learning_records.append("opened", rec_id, ledger, title="test rec", materiality="material")
            learning_records.append("admitted", rec_id, ledger)
            _git(wt, "add", "test/shiploop_e2e/learning-records.jsonl")
            _git(wt, "commit", "-q", "-m", "add record")
            pre_sha = _git(wt, "rev-parse", "HEAD")

            stage = tmp_path / "stage"

            def fake_improver(worktree, prompt_text, stage_dir, case, profile, **_kw):
                stage_dir.mkdir(parents=True, exist_ok=True)
                (stage_dir / "events.jsonl").write_text(json.dumps({"type": "result", "result": "{}"}) + "\n", encoding="utf-8")
                if stage_dir.name == "improve":
                    plan_file = stage / "fix-plan.md"
                    plan_file.write_text("# Fix Plan\nHypothesis\n", encoding="utf-8")
                    (worktree / "skills" / "shiploop" / "SKILL.md").write_text("# broken edit\n", encoding="utf-8")
                    (worktree / "changes" / "shiploop").mkdir(parents=True, exist_ok=True)
                    (worktree / "changes" / "shiploop" / "fix.md").write_text("---\nbump: patch\n---\nFix.\n", encoding="utf-8")
                    _git(worktree, "add", "skills/shiploop/SKILL.md", "changes/shiploop/fix.md")
                    _git(worktree, "commit", "-q", "-m", "bad fix")
                else:
                    (worktree / "skills" / "shiploop" / "SKILL.md").write_text("# still broken\n", encoding="utf-8")
                    _git(worktree, "add", "skills/shiploop/SKILL.md")
                    _git(worktree, "commit", "-q", "-m", "failed repair")
                return {
                    "process": {"status": "exited", "returncode": 0},
                    "report": {},
                    "base": pre_sha,
                    "commits": [_git(worktree, "rev-parse", "HEAD")],
                    "changed": ["skills/shiploop/SKILL.md", "changes/shiploop/fix.md"],
                    "out_of_scope": [],
                    "uncommitted": [],
                    "withheld": [],
                    "held_out_named": 0,
                    "grading": {"changed": []},
                }

            res = fixer.apply_fix_cycle(
                wt,
                campaign_id="redtest",
                case="battleship",
                cycle_num=1,
                mode="nontrivial",
                findings=[{"id": "D1", "title": "Fix"}],
                stage=stage,
                args=_sample_args(),
                record_ids=[rec_id],
                verify_fn=lambda *_a, **_k: {"pass": False, "failed_step": "quick_tier", "tail": "FAIL quick"},
                improver_fn=fake_improver,
            )
            self.assertEqual(res["status"], "rejected")
            self.assertEqual(res["rejected_ref"], "refs/shiploop-sail/redtest/battleship-c1")
            self.assertTrue(Path(res["rejected_patch"]).is_file())
            self.assertEqual(_git(wt, "rev-parse", "HEAD"), pre_sha)
            folded = learning_records.current(ledger)[rec_id]
            self.assertEqual(folded["status"], "deferred")

    def test_withheld_crash_recovery_wiring_halt_and_hosted_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)

            # 1. Withheld crash recovery via --resume
            out = tmp_path / "camp-resume"
            out.mkdir(parents=True)
            (out / "live").mkdir()
            (out / "logs").mkdir()
            (out / "stages").mkdir()
            wt, branch = git_ops.create_worktree(repo, "camp-resume")
            held_rel = "test/shiploop_e2e/checks/held_out.py"
            _git(wt, "update-index", "--skip-worktree", "--", held_rel)
            (wt / held_rel).unlink()
            self.assertFalse((wt / held_rel).exists())

            (out / "voyage-state.json").write_text(json.dumps({
                "schema": "sail-shiploop/v1",
                "campaign_id": "camp-resume",
                "status": "RUNNING",
                "source_label": "cases",
                "source_mode": "checkout",
                "worktree": str(wt),
                "branch": branch,
                "started_at": "2026-12-01T00:00:00Z",
                "updated_at": "2026-12-01T00:00:00Z",
                "hub_url": None,
                "total_fixes": 0,
                "dirty_fix_since_last_e2e": False,
                "stop_reason": None,
                "passed_run_dirs": {},
                "confirmation_smoke": None,
                "delivery": None,
                "rungs": [{"case": "hello", "role": "case", "follows": None, "verify_auto_hub": False, "status": "pending", "attempts": []}],
            }), encoding="utf-8")

            # 2. Wiring failure (invoked=False) halts immediately with HALT_ENV_WIRING
            def fail_wiring(cmd, *, cwd, env, log_path, quiet, active_holder):
                rdir = Path(cmd[cmd.index("--output") + 1])
                self._write_fake_run_result(rdir, "hello", passed=False, invoked=False, plugin=True)
                return 1

            args = _sample_args(cases="hello", output=out, resume=True)
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc = voyage.run_voyage(
                    args,
                    repo_root=repo,
                    run_subprocess_fn=fail_wiring,
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc, 1)
            self.assertTrue((wt / held_rel).is_file())
            self.assertEqual(json.loads((out / "voyage-state.json").read_text())["status"], "HALT_ENV_WIRING")

            # 3. Hosted preflight runs before Rung 1 and blocks early
            out_host = tmp_path / "camp-hosted"
            ran_rung1 = []
            with self.assertRaises(SystemExit) as cm:
                voyage.run_voyage(
                    _sample_args(cases="hello", include_hosted=["cloudybot"], output=out_host),
                    repo_root=repo,
                    hosted_preflight_fn=lambda *_a: (_ for _ in ()).throw(SystemExit("missing sf creds")),
                    run_subprocess_fn=lambda *a, **k: (ran_rung1.append(1) or 0),
                )
            self.assertIn("missing sf creds", str(cm.exception))
            self.assertEqual(ran_rung1, [])
            self.assertFalse((repo / ".worktrees" / "sail-camp-hosted").exists())

    def test_resume_after_halt_resets_status_and_completes_remaining_rungs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "camp halt"
            out.mkdir(parents=True)
            (out / "live" / "hello-c1" / "work").mkdir(parents=True)
            (out / "logs").mkdir()
            (out / "stages").mkdir()
            self._write_fake_run_result(out / "live" / "hello-c1", "hello", passed=True)
            # Dispose work/.git on non-predecessor passed rung to verify resume does not needlessly re-run it
            (out / "live" / "hello-c1" / "work" / ".git").rmdir()
            wt, branch = git_ops.create_worktree(repo, "camp-halt")

            (out / "voyage-state.json").write_text(json.dumps({
                "schema": "sail-shiploop/v1",
                "campaign_id": "camp-halt",
                "status": "HALT_INTERRUPTED",
                "source_label": "cases",
                "source_mode": "checkout",
                "worktree": str(wt),
                "branch": branch,
                "started_at": "2026-12-01T00:00:00Z",
                "updated_at": "2026-12-01T00:00:00Z",
                "hub_url": None,
                "total_fixes": 0,
                "dirty_fix_since_last_e2e": False,
                "stop_reason": "interrupted by signal",
                "passed_run_dirs": {"hello": str(out / "live" / "hello-c1")},
                "confirmation_smoke": None,
                "delivery": None,
                "rungs": [
                    {"case": "hello", "role": "gate", "follows": None, "verify_auto_hub": False, "status": "PASS", "attempts": [{"cycle": 1, "pass": True}]},
                    {"case": "csv-report", "role": "case", "follows": None, "verify_auto_hub": False, "status": "pending", "attempts": []},
                ],
            }), encoding="utf-8")

            ran = []

            def fake_sub(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                rdir = Path(cmd[cmd.index("--output") + 1])
                ran.append(case)
                self._write_fake_run_result(rdir, case, passed=True)
                return 0

            args = _sample_args(cases="hello,csv-report", output=out, resume=True)
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc = voyage.run_voyage(
                    args,
                    repo_root=repo,
                    run_subprocess_fn=fake_sub,
                    review_fn=lambda *_a, **_k: _make_v2_review([]),
                    judge_fn=lambda _d, rev, **_k: _make_verdict(rev, []),
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc, 0)
            self.assertEqual(ran, ["csv-report"])
            self.assertEqual(json.loads((out / "voyage-state.json").read_text())["status"], "PASS")

    def test_output_dir_with_spaces_sanitizes_branch_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "my campaign dir"

            def fake_sub(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                rdir = Path(cmd[cmd.index("--output") + 1])
                self._write_fake_run_result(rdir, case, passed=True)
                return 0

            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc = voyage.run_voyage(
                    _sample_args(cases="hello", output=out),
                    repo_root=repo,
                    run_subprocess_fn=fake_sub,
                    review_fn=lambda *_a, **_k: _make_v2_review([]),
                    judge_fn=lambda _d, rev, **_k: _make_verdict(rev, []),
                    hub_start_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc, 0)
            state = json.loads((out / "voyage-state.json").read_text())
            self.assertNotIn(" ", state["branch"])
            self.assertTrue(state["branch"].startswith("sail/my-campaign-dir"))

    def test_strict_nontrivial_fix_passes_parallel_and_rolls_back_on_drop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            wt, _ = git_ops.create_worktree(repo, "strictdrop")
            pre_sha = _git(wt, "rev-parse", "HEAD")
            stage = tmp_path / "stage"

            def fake_improver(worktree, prompt_text, stage_dir, case, profile, **_kw):
                stage_dir.mkdir(parents=True, exist_ok=True)
                (stage_dir / "events.jsonl").write_text(json.dumps({"type": "result", "result": "{}"}) + "\n", encoding="utf-8")
                (stage / "fix-plan.md").write_text("# Plan\nHypothesis\n", encoding="utf-8")
                (worktree / "skills" / "shiploop" / "SKILL.md").write_text("# strict edit\n", encoding="utf-8")
                (worktree / "changes" / "shiploop").mkdir(parents=True, exist_ok=True)
                (worktree / "changes" / "shiploop" / "strict.md").write_text("---\nbump: patch\n---\nStrict.\n", encoding="utf-8")
                _git(worktree, "add", "skills/shiploop/SKILL.md", "changes/shiploop/strict.md")
                _git(worktree, "commit", "-q", "-m", "strict candidate")
                return {
                    "process": {"status": "exited", "returncode": 0},
                    "report": {},
                    "base": pre_sha,
                    "commits": [_git(worktree, "rev-parse", "HEAD")],
                    "changed": ["skills/shiploop/SKILL.md", "changes/shiploop/strict.md"],
                    "out_of_scope": [],
                    "uncommitted": [],
                    "withheld": [],
                    "held_out_named": 0,
                    "grading": {"changed": []},
                }

            seen_parallel = []

            def fake_strict(_epoch, _rec, _pred, _ctrl, _cand, _cases, _drv, _cal, s_args, _ledger, **_kw):
                seen_parallel.append((s_args.parallel, s_args.skip_reviews, s_args.budget))
                return {"decision": "DROP", "reasons": ["no gain"]}

            with mock.patch.object(fixer, "_build_plugin", return_value=wt / "skills" / "shiploop"):
                res = fixer.apply_fix_cycle(
                    wt,
                    campaign_id="strictdrop",
                    case="hello",
                    cycle_num=1,
                    mode="nontrivial",
                    findings=[{"id": "D1", "title": "Fix"}],
                    stage=stage,
                    args=_sample_args(strict=True, attempts=2, tolerance=0.25),
                    verify_fn=lambda *_a, **_k: {"pass": True, "failed_step": None, "tail": ""},
                    improver_fn=fake_improver,
                    strict_qualify_fn=fake_strict,
                )
            self.assertEqual(seen_parallel, [(1, False, None)])
            self.assertEqual(res["status"], "rejected")
            self.assertEqual(_git(wt, "rev-parse", "HEAD"), pre_sha)

    def test_resume_syncs_worktree_from_repo_head_and_halts_on_conflict(self) -> None:
        # Case 1: clean non-rebasing merge from repo HEAD before resuming remaining rungs.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "camp-sync"
            out.mkdir(parents=True)
            (out / "live" / "hello-c1" / "work").mkdir(parents=True)
            (out / "logs").mkdir()
            (out / "stages").mkdir()
            self._write_fake_run_result(out / "live" / "hello-c1", "hello", passed=True)
            (out / "live" / "hello-c1" / "work" / ".git").rmdir()

            wt, branch = git_ops.create_worktree(repo, "camp-sync")
            (wt / "worktree-note.txt").write_text("from worktree\n", encoding="utf-8")
            _git(wt, "add", "worktree-note.txt")
            _git(wt, "commit", "-q", "-m", "worktree fix")

            (repo / "skills" / "shiploop" / "sync-note.txt").write_text("from main\n", encoding="utf-8")
            _git(repo, "add", "skills/shiploop/sync-note.txt")
            _git(repo, "commit", "-q", "-m", "main shiploop update")
            main_sha = _git(repo, "rev-parse", "HEAD")

            (out / "voyage-state.json").write_text(json.dumps({
                "schema": "sail-shiploop/v1",
                "campaign_id": "camp-sync",
                "status": "HALT_MAX_CYCLES",
                "source_label": "cases",
                "source_mode": "marketplace",
                "worktree": str(wt),
                "branch": branch,
                "started_at": "2026-12-01T00:00:00Z",
                "updated_at": "2026-12-01T00:00:00Z",
                "hub_url": None,
                "total_fixes": 0,
                "dirty_fix_since_last_e2e": False,
                "stop_reason": "checkers exceeded --max-cycles-per-rung 3",
                "passed_run_dirs": {"hello": str(out / "live" / "hello-c1")},
                "confirmation_smoke": None,
                "delivery": None,
                "rungs": [
                    {"case": "hello", "role": "gate", "follows": None, "verify_auto_hub": False, "status": "PASS", "attempts": [{"cycle": 1, "pass": True}]},
                    {"case": "csv-report", "role": "case", "follows": None, "verify_auto_hub": False, "status": "pending", "attempts": []},
                ],
            }), encoding="utf-8")

            seen_sources = []

            def fake_sub(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                seen_sources.append(cmd[cmd.index("--source") + 1])
                rdir = Path(cmd[cmd.index("--output") + 1])
                self._write_fake_run_result(rdir, case, passed=True)
                return 0

            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc = voyage.run_voyage(
                    _sample_args(cases="hello,csv-report", source="marketplace", output=out, resume=True),
                    repo_root=repo,
                    run_subprocess_fn=fake_sub,
                    review_fn=lambda *_a, **_k: _make_v2_review([]),
                    judge_fn=lambda _d, rev, **_k: _make_verdict(rev, []),
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc, 0)
            self.assertEqual(seen_sources, ["checkout"])
            self.assertEqual(git_ops.git_run(wt, "merge-base", "--is-ancestor", main_sha, "HEAD").returncode, 0)
            self.assertTrue((wt / "worktree-note.txt").is_file())
            self.assertTrue((wt / "skills" / "shiploop" / "sync-note.txt").is_file())
            self.assertGreaterEqual(int(_git(wt, "rev-list", "--count", "--merges", "HEAD")), 1)
            state_ok = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state_ok["status"], "PASS")
            self.assertFalse(state_ok["dirty_fix_since_last_e2e"])

        # Case 2: conflicting merge aborts cleanly and halts with HALT_SYNC_CONFLICT.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "camp-conflict"
            out.mkdir(parents=True)
            (out / "logs").mkdir()
            (out / "stages").mkdir()

            wt, branch = git_ops.create_worktree(repo, "camp-conflict")
            (wt / "skills" / "shiploop" / "SKILL.md").write_text("# worktree change\n", encoding="utf-8")
            _git(wt, "add", "skills/shiploop/SKILL.md")
            _git(wt, "commit", "-q", "-m", "worktree edit")
            pre_wt_sha = _git(wt, "rev-parse", "HEAD")

            (repo / "skills" / "shiploop" / "SKILL.md").write_text("# main conflicting change\n", encoding="utf-8")
            _git(repo, "add", "skills/shiploop/SKILL.md")
            _git(repo, "commit", "-q", "-m", "main edit")

            (out / "voyage-state.json").write_text(json.dumps({
                "schema": "sail-shiploop/v1",
                "campaign_id": "camp-conflict",
                "status": "HALT_INTERRUPTED",
                "source_label": "cases",
                "source_mode": "marketplace",
                "worktree": str(wt),
                "branch": branch,
                "started_at": "2026-12-01T00:00:00Z",
                "updated_at": "2026-12-01T00:00:00Z",
                "hub_url": None,
                "total_fixes": 0,
                "dirty_fix_since_last_e2e": False,
                "stop_reason": "interrupted",
                "passed_run_dirs": {},
                "confirmation_smoke": None,
                "delivery": None,
                "rungs": [
                    {"case": "hello", "role": "gate", "follows": None, "verify_auto_hub": False, "status": "pending", "attempts": []},
                ],
            }), encoding="utf-8")

            rc = voyage.run_voyage(
                _sample_args(cases="hello", output=out, resume=True),
                repo_root=repo,
                run_subprocess_fn=lambda *_a, **_k: self.fail("should not launch rung on sync conflict"),
                hub_ensure_fn=lambda *a, **k: None,
                hub_stop_fn=lambda *a, **k: True,
            )
            self.assertEqual(rc, 1)
            self.assertNotEqual(git_ops.git_run(wt, "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode, 0)
            self.assertEqual(_git(wt, "rev-parse", "HEAD"), pre_wt_sha)
            state_bad = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state_bad["status"], "HALT_SYNC_CONFLICT")
            self.assertIn("failed", state_bad["stop_reason"])

    # The two findings checkers-c3 of sail-pass-20261202-135838 admitted; a resume re-ran that cycle and dropped them.
    RECORDED_FINDING_IDS = ["D-MUTATION-MUTATES-E2E-SCRIPT", "D-ENTRY-START-NESTED-MARKDOWN"]

    def _material_discovery(self, did: str) -> dict:
        return {
            "id": did,
            "title": f"Material finding {did}",
            "evidence": [{"reference": "result.json", "observation": "o", "interpretation": "i"}],
            "mission_anchor": {"clause_id": "S-1", "relationship": "supports", "challenge": ""},
            "materiality": "material",
            "confidence": "high",
            "potential_impact": "high",
            "alternatives": ["none"],
            "next_experiment": "re-run",
            "target": "shiploop",
            "files": ["skills/shiploop/SKILL.md"],
            "proposal": "fix it",
            "implementation_eligible": True,
            "proposed_disposition": "implement",
            "symptom": {"trace": self.FAKE_SYMPTOM},
        }

    def _findings_on_c1_review(self, run_dir, **_kwargs):
        ids = self.RECORDED_FINDING_IDS if run_dir.name.endswith("-c1") else []
        return _make_v2_review([self._material_discovery(d) for d in ids])

    def _run_hello_voyage(self, repo: Path, out: Path, launches: list[str], *, fix_fn, review_fn=None,
                          resume: bool = False, write_run=None, **arg_overrides) -> int:
        """Run a passing one-rung `hello` voyage whose launches are counted by live directory name; `write_run(folder)`,
        if given, writes each run's result in place of a passing one."""
        def counting_sub(cmd, *, cwd, env, log_path, quiet, active_holder):
            rdir = Path(cmd[cmd.index("--output") + 1])
            launches.append(rdir.name)
            if write_run is not None:
                write_run(rdir)
            else:
                self._write_fake_run_result(rdir, "hello", passed=True)
            return 0

        def supporting_judge(_run_dir, rev, **_kwargs):
            return _make_verdict(rev, [
                {"id": d["id"], "status": "supported", "reason": "ok", "evidence": ["result.json"], "disposition": "implement"}
                for d in rev.get("discoveries") or []
            ])

        with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
            return voyage.run_voyage(
                _sample_args(cases="hello", output=out, resume=resume, **arg_overrides),
                repo_root=repo,
                run_subprocess_fn=counting_sub,
                review_fn=review_fn or self._findings_on_c1_review,
                judge_fn=supporting_judge,
                fix_fn=fix_fn,
                hub_start_fn=lambda *a, **k: None,
                hub_ensure_fn=lambda *a, **k: None,
                hub_stop_fn=lambda *a, **k: True,
            )

    @staticmethod
    def _recording_fix(calls: list[dict]):
        def fake_fix(worktree, *, stage, mode, findings, record_ids, cycle_num, **_kwargs):
            calls.append({
                "cycle": cycle_num,
                "mode": mode,
                "ids": [f["id"] for f in findings],
                "record_ids": list(record_ids),
                "head": _git(worktree, "rev-parse", "HEAD"),
                "stale_plan": (stage / "fix-plan.md").exists(),
            })
            (worktree / "skills" / "shiploop" / "SKILL.md").write_text(f"# fixed c{cycle_num}\n", encoding="utf-8")
            _git(worktree, "add", "skills/shiploop/SKILL.md")
            _git(worktree, "commit", "-q", "-m", f"fix: c{cycle_num}")
            return {"status": "applied", "mode": mode, "commit": _git(worktree, "rev-parse", "--short", "HEAD")}
        return fake_fix

    def test_resume_applies_recorded_nontrivial_triage_without_rerunning_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"
            launches: list[str] = []
            fix_calls: list[dict] = []

            rc = self._run_hello_voyage(repo, out, launches, fix_fn=self._recording_fix(fix_calls), max_cycles_per_rung=1)
            self.assertEqual(rc, 1)
            halted = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual(halted["status"], "HALT_MAX_CYCLES")
            self.assertEqual((launches, fix_calls), (["hello-c1"], []))
            recorded = halted["rungs"][0]["attempts"][0]
            self.assertEqual([f["id"] for f in recorded["triage"]["non_trivial"]], self.RECORDED_FINDING_IDS)

            banners = io.StringIO()
            with redirect_stdout(banners):
                rc = self._run_hello_voyage(repo, out, launches, fix_fn=self._recording_fix(fix_calls),
                                            resume=True, max_cycles_per_rung=3, quiet=False)
            self.assertEqual(launches, ["hello-c1", "hello-c2"], "the resume re-ran the cycle it had already assessed")
            self.assertEqual(rc, 0)
            self.assertIn("[sail] RESUMED_TRIAGE: hello-c1", banners.getvalue())
            self.assertEqual([(c["cycle"], c["mode"], c["ids"]) for c in fix_calls],
                             [(1, "nontrivial", self.RECORDED_FINDING_IDS)])
            self.assertEqual(len(recorded.get("record_ids") or []), 2)
            self.assertTrue(all(learning_records.RECORD_ID.fullmatch(r) for r in recorded["record_ids"]))
            self.assertEqual(fix_calls[0]["record_ids"], recorded["record_ids"])
            self.assertEqual(sorted(p.name for p in (out / "live").iterdir()), ["hello-c1", "hello-c2"])
            state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            attempts = state["rungs"][0]["attempts"]
            self.assertEqual([a["cycle"] for a in attempts], [1, 2])
            self.assertEqual(attempts[0]["learnings_commit"], recorded["learnings_commit"])
            self.assertEqual(attempts[0]["fix"]["status"], "applied")
            self.assertEqual(state["status"], "PASS")

    def test_resume_rolls_back_interrupted_fix_before_sync_and_reapplies_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"
            launches: list[str] = []
            partial: dict[str, str] = {}

            def dying_fix(worktree, *, stage, **_kwargs):
                partial["pre"] = _git(worktree, "rev-parse", "HEAD")
                stage.mkdir(parents=True, exist_ok=True)
                (stage / "fix-plan.md").write_text("# Plan of the session that died\n", encoding="utf-8")
                skill = worktree / "skills" / "shiploop" / "SKILL.md"
                skill.write_text("# partial improver commit\n", encoding="utf-8")
                _git(worktree, "add", "skills/shiploop/SKILL.md")
                _git(worktree, "commit", "-q", "-m", "improver: partial work")
                partial["sha"] = _git(worktree, "rev-parse", "HEAD")
                skill.write_text("# uncommitted improver edit\n", encoding="utf-8")
                raise RuntimeError("improver session died")

            with self.assertRaisesRegex(RuntimeError, "improver session died"):
                self._run_hello_voyage(repo, out, launches, fix_fn=dying_fix)
            crashed = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual(crashed["rungs"][0]["attempts"][0]["fix"],
                             {"status": "in_progress", "mode": "nontrivial", "pre_fix_sha": partial["pre"]})
            self.assertEqual(crashed["status"], "HALT_ERROR")
            wt = Path(crashed["worktree"])
            ref = f"refs/shiploop-sail/{crashed['campaign_id']}/hello-interrupted-c1"

            # main moves on while the voyage is down, so the resume must also merge repo HEAD.
            (repo / "README.md").write_text("main moved on\n", encoding="utf-8")
            _git(repo, "add", "README.md")
            _git(repo, "commit", "-q", "-m", "docs: main moved on")
            root_sha = _git(repo, "rev-parse", "HEAD")

            fix_calls: list[dict] = []
            banners = io.StringIO()
            with redirect_stdout(banners):
                rc = self._run_hello_voyage(repo, out, launches, fix_fn=self._recording_fix(fix_calls),
                                            resume=True, quiet=False)
            self.assertEqual(rc, 0)
            self.assertIn("[sail] ROLLED_BACK: hello-c1", banners.getvalue())
            self.assertEqual(launches, ["hello-c1", "hello-c2"])
            self.assertEqual([(c["cycle"], c["ids"]) for c in fix_calls], [(1, self.RECORDED_FINDING_IDS)])
            self.assertFalse(fix_calls[0]["stale_plan"], "the re-applied fix saw the dead session's fix-plan.md")
            # The sync merge sits on the rolled-back commit; the partial commit is reachable only from its ref.
            head_at_fix = fix_calls[0]["head"]
            self.assertEqual(_git(wt, "rev-parse", f"{head_at_fix}^1"), partial["pre"])
            self.assertEqual(_git(wt, "rev-parse", f"{head_at_fix}^2"), root_sha)
            for tip in (head_at_fix, "HEAD"):
                self.assertNotEqual(git_ops.git_run(wt, "merge-base", "--is-ancestor", partial["sha"], tip).returncode, 0)
            self.assertEqual(_git(wt, "rev-parse", ref), partial["sha"])
            state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            attempt = state["rungs"][0]["attempts"][0]
            kept = out / "stages" / "hello-c1" / "interrupted-fix"
            self.assertEqual(attempt["interrupted_fix"],
                             {"pre_fix_sha": partial["pre"], "ref": ref, "patch": str(kept / "rejected.patch")})
            self.assertIn("# uncommitted improver edit", (kept / "rejected.patch").read_text(encoding="utf-8"))
            self.assertTrue((kept / "nontrivial-fix" / "fix-plan.md").is_file())
            self.assertEqual(attempt["fix"]["status"], "applied")
            self.assertEqual([a["cycle"] for a in state["rungs"][0]["attempts"]], [1, 2])
            self.assertEqual(state["status"], "PASS")

    @unittest.skipUnless(threading.current_thread() is threading.main_thread(),
                         "run_voyage installs its signal handlers only on the main thread")
    def test_signal_during_assessment_halts_before_starting_fix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"
            launches: list[str] = []
            fix_calls: list[dict] = []

            def interrupted_review(run_dir, **kwargs):
                signal.raise_signal(signal.SIGINT)  # what Ctrl-C does while the reviewer runs
                return self._findings_on_c1_review(run_dir, **kwargs)

            rc = self._run_hello_voyage(repo, out, launches, fix_fn=self._recording_fix(fix_calls),
                                        review_fn=interrupted_review)
            self.assertEqual(fix_calls, [], "an improver session started after the signal")
            self.assertEqual(rc, 1)
            halted = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual((halted["status"], halted["stop_reason"]), ("HALT_INTERRUPTED", "interrupted by signal"))
            # The assessment the signal came in is cut short (Ctrl-C stops the running session): no attempt is recorded,
            # and the finished run waits to be assessed on resume, without being launched again.
            self.assertEqual(halted["rungs"][0]["attempts"], [])
            self.assertEqual(halted["rungs"][0]["unassessed_run"]["cycle"], 1)

            rc = self._run_hello_voyage(repo, out, launches, fix_fn=self._recording_fix(fix_calls), resume=True)
            self.assertEqual(rc, 0)
            self.assertEqual(launches, ["hello-c1", "hello-c2"])
            self.assertEqual([(c["cycle"], c["ids"]) for c in fix_calls], [(1, self.RECORDED_FINDING_IDS)])

    def test_the_next_run_of_the_case_counts_the_symptom_again_and_sets_verified_from_it(self) -> None:
        """The fix's symptom is counted on the run that raised it and again on the next run of that case: `gone` (the run
        finished, count 0) verifies the defect and its record; `came back` (count above 0) and `not reached` (the run did
        not finish) leave both open, and the closing audit does not pass a voyage over them."""
        refusal = json.dumps({"verb": "check", "exit": 2, "error": self.FAKE_SYMPTOM})
        scenarios = {
            "gone": dict(c2=dict(trace=[], status="done", passed=True), result="gone", after=0,
                         defect="verified", record="verified", rc=0, status="PASS"),
            "came back": dict(c2=dict(trace=[refusal], status="done", passed=True), result="came back", after=1,
                              defect="came back", record="admitted", rc=1, status="HALT_HOLISTIC_FINDINGS"),
            "not reached": dict(c2=dict(trace=[], status="stopped", passed=False), result="not reached", after=0,
                                defect="not reached", record="admitted", rc=1, status="HALT_FAILED"),
        }
        for name, scenario in scenarios.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp).resolve()
                repo, _ = _init_temp_repo(tmp_path)
                out = tmp_path / "campaign"
                launches: list[str] = []
                fix_calls: list[dict] = []

                def write_run(rdir: Path, c2: dict = scenario["c2"]) -> None:
                    if rdir.name == "hello-c1":
                        self._write_fake_run_result(rdir, "hello", passed=True, trace=[refusal, refusal])
                    else:
                        self._write_fake_run_result(rdir, "hello", **c2)

                rc = self._run_hello_voyage(
                    repo, out, launches, fix_fn=self._recording_fix(fix_calls), write_run=write_run,
                    review_fn=lambda run_dir, **_k: _make_v2_review(
                        [self._material_discovery("D-A")] if run_dir.name == "hello-c1" else []))
                state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
                self.assertEqual((rc, state["status"]), (scenario["rc"], scenario["status"]))
                self.assertEqual(launches, ["hello-c1", "hello-c2"])
                first = state["rungs"][0]["attempts"][0]
                self.assertEqual([(f["id"], f["symptom_count"]) for f in first["triage"]["non_trivial"]], [("D-A", 2)])
                fix = first["fix"]
                record = first["triage"]["non_trivial"][0]["record"]
                self.assertEqual(
                    [(s["finding"], s["record"], s["before"], s["after"], s["result"], s["cycle"]) for s in fix["symptoms"]],
                    [("D-A", record, 2, scenario["after"], scenario["result"], 2)])
                defect = state["open_defects"][0]
                self.assertEqual((defect["id"], defect["status"], defect["fix_commit"]), ("D-A", scenario["defect"], fix["commit"]))
                self.assertEqual(defect["verified_cycle"], 2 if scenario["result"] == "gone" else None)
                ledger = Path(state["worktree"]) / "test" / "shiploop_e2e" / "learning-records.jsonl"
                measured = [row for row in learning_records.rows(ledger) if row["event"] == "measured"]
                self.assertEqual([(row["record"], row["fix_commit"], row["result"], row["before"], row["after"])
                                  for row in measured], [(record, fix["commit"], scenario["result"], 2, scenario["after"])])
                self.assertEqual(learning_records.current(ledger)[record]["status"], scenario["record"])
                live = learning_records.reviewer_view(ledger).split("Recently settled")[0]
                self.assertEqual(record in live, scenario["result"] != "gone",
                                 "the reviewer lists a fixed record until its result is gone")
                pair = f"D-A: 2 -> {scenario['after']}, {scenario['result']}"
                self.assertIn(pair, (out / "voyage-log.md").read_text(encoding="utf-8"))
                self.assertIn(pair.replace(">", "&gt;"), (out / "voyage-summary.html").read_text(encoding="utf-8"))

    def _minor_discovery(self, did: str) -> dict:
        found = self._material_discovery(did)
        found.update(materiality="minor", potential_impact="small", next_experiment="none", proposal="tweak wording")
        return found

    def _sail(self, repo: Path, out: Path, launches: list[str], *, cases: str, findings: dict[str, list[dict]],
              fix_fn, resume: bool = False, kill_at: tuple[str, str] | None = None,
              banners: list[tuple[str, str]] | None = None, failing: tuple[str, ...] = ()):
        """Sail a voyage whose runs pass, but for the run folders named in `failing`; the reviewer reports
        `findings[<run folder>]`, the judge supports them.

        With `kill_at` (a banner's phase and the start of its detail) the engine stops there as a SIGKILL would stop
        it: no handler's save counts, so the state file is put back as it was on disk at that banner. Returns the
        return code, or "killed".
        """
        state_file = out / "voyage-state.json"
        on_disk: dict[str, str] = {}

        def sub(cmd, *, cwd, env, log_path, quiet, active_holder):
            rdir = Path(cmd[cmd.index("--output") + 1])
            launches.append(rdir.name)
            self._write_fake_run_result(rdir, cmd[cmd.index("--case") + 1], passed=rdir.name not in failing)
            return 0

        def judge_fn(_run_dir, rev, **_kwargs):
            return _make_verdict(rev, [
                {"id": d["id"], "status": "supported", "reason": "ok", "evidence": ["result.json"],
                 "disposition": "implement" if d["materiality"] == "material" else "defer"}
                for d in rev.get("discoveries") or []
            ])

        def banner(phase, detail=""):
            if banners is not None:
                banners.append((phase, detail))
            if kill_at and phase == kill_at[0] and detail.startswith(kill_at[1]):
                on_disk["state"] = state_file.read_text(encoding="utf-8")
                raise _Killed(f"{phase}: {detail}")

        with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"), \
                mock.patch.object(report, "emit_banner", side_effect=banner):
            try:
                return voyage.run_voyage(
                    _sample_args(cases=cases, output=out, resume=resume, quiet=False),
                    repo_root=repo,
                    run_subprocess_fn=sub,
                    review_fn=lambda run_dir, **_k: _make_v2_review(list(findings.get(run_dir.name, []))),
                    judge_fn=judge_fn,
                    fix_fn=fix_fn,
                    hub_start_fn=lambda *a, **k: None,
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            except _Killed:
                state_file.write_text(on_disk["state"], encoding="utf-8")
                return "killed"

    @staticmethod
    def _committing_fix(calls: list[dict]):
        """A fix that commits a change no other call makes, so each kept fix has its own commit."""
        def fake_fix(worktree, *, case, cycle_num, mode, **_kwargs):
            n = len(calls) + 1
            skill = worktree / "skills" / "shiploop" / "SKILL.md"
            skill.write_text(skill.read_text(encoding="utf-8") + f"fix {n}: {case} c{cycle_num}\n", encoding="utf-8")
            _git(worktree, "add", "skills/shiploop/SKILL.md")
            _git(worktree, "commit", "-q", "-m", f"fix {n}: {case} c{cycle_num}")
            calls.append({"case": case, "cycle": cycle_num, "mode": mode, "commit": _git(worktree, "rev-parse", "HEAD")})
            return {"status": "applied", "mode": mode, "commit": calls[-1]["commit"][:9]}
        return fake_fix

    @staticmethod
    def _rejecting_fix(calls: list[dict]):
        def fake_fix(worktree, *, case, cycle_num, mode, **_kwargs):
            calls.append({"case": case, "cycle": cycle_num, "mode": mode})
            return {"status": "rejected", "mode": mode, "reason": "verification failed at quick_tier", "rejected_ref": None}
        return fake_fix

    def _stop_then_resume(self, tmp_path: Path, scenario: dict) -> dict:
        """Sail until the first fix ends, stop there (its halt, or a kill at a banner), then `--resume`."""
        repo, _ = _init_temp_repo(tmp_path)
        out = tmp_path / "campaign"
        launches: list[str] = []
        before: list[dict] = []
        after: list[dict] = []
        first_fix = self._rejecting_fix(before) if scenario["fix"] == "rejected" else self._committing_fix(before)
        failing = tuple(scenario.get("failing") or ())
        banners: list[tuple[str, str]] = []
        first = self._sail(repo, out, launches, cases=scenario["cases"], findings=scenario["findings"],
                           fix_fn=first_fix, kill_at=scenario.get("kill_at"), failing=failing, banners=banners)
        stopped = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
        rc = self._sail(repo, out, launches, cases=scenario["cases"], findings=scenario["findings"],
                        fix_fn=self._committing_fix(after), resume=True, failing=failing)
        state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
        return {"first": first, "stopped": stopped, "rc": rc, "state": state, "launches": launches,
                "fixes_before": before, "fixes_after": after, "worktree": Path(state["worktree"]), "out": out,
                "banners": banners}

    def test_a_kill_between_finished_units_resumes_without_repeating_or_losing_one(self) -> None:
        # The three trivial-fix scenarios are gone with the trivial fix (a minor finding starts no improver); in their
        # place: a recorded minor finding, a rejected fix on a passing rung, and a kept material fix, each killed between
        # units. The rejected material fix killed at its halt now has a run that failed: only that one halts.
        minor = {"hello-c1": [self._minor_discovery("D-minor-hello")]}
        material = {"hello-c1": [self._material_discovery("D-A")]}
        both = "hello,csv-report"
        scenarios = {
            "minor finding recorded, killed before its rung advances": dict(
                cases=both, findings=minor, fix="none", kill_at=("ADVANCING", "hello"),
                launches=["hello-c1", "csv-report-c1"], fixes_on_resume=0),
            "kept material fix, killed before the next launch": dict(
                cases="hello", findings=material, fix="kept", kill_at=("LAUNCHING", "hello cycle 2"),
                launches=["hello-c1", "hello-c2"], fixes_on_resume=0),
            "clean pass, killed before the next launch": dict(
                cases=both, findings={}, fix="none", kill_at=("LAUNCHING", "csv-report"),
                launches=["hello-c1", "csv-report-c1"], fixes_on_resume=0),
            "rejected fix on a passing rung, killed before the next launch": dict(
                cases=both, findings=material, fix="rejected", kill_at=("LAUNCHING", "csv-report"),
                launches=["hello-c1", "csv-report-c1"], fixes_on_resume=0),
            "rejected material fix, killed at its halt": dict(
                cases="hello", findings=material, fix="rejected", kill_at=("HALT_VERIFICATION_RED", ""),
                failing=("hello-c1",), launches=["hello-c1", "hello-c1", "hello-c2"], fixes_on_resume=1),
        }
        for name, scenario in scenarios.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                got = self._stop_then_resume(Path(tmp).resolve(), scenario)
                self.assertEqual(got["first"], "killed")
                self.assertEqual((got["rc"], got["state"]["status"]), (0, "PASS"))
                self.assertEqual(got["launches"], scenario["launches"], "a finished cycle was launched again")
                self.assertEqual(len(got["fixes_after"]), scenario["fixes_on_resume"],
                                 "the resume ran the improver again for a fix that had already ended")
                if scenario["fix"] == "kept" and scenario["findings"]:
                    self.assertEqual(len(got["fixes_before"]), 1)
                    kept = got["fixes_before"][0]["commit"]
                    self.assertEqual(git_ops.git_run(got["worktree"], "merge-base", "--is-ancestor", kept, "HEAD").returncode, 0,
                                     "the kept fix's commit is no longer on the branch")
                    self.assertEqual(got["state"]["total_fixes"], 1)
                    self.assertEqual(got["state"]["rungs"][0]["attempts"][0]["fix"]["status"], "applied")

    def test_a_rejected_fix_sails_on_from_a_passing_rung_and_halts_on_a_failing_one(self) -> None:
        # Replaces test_resume_after_a_rejected_fix_advances_a_trivial_one_and_runs_a_material_cycle_again. Given up: the
        # rejected trivial fix (gone), and HALT_VERIFICATION_RED for a rejected fix on a rung whose run passed; that
        # fix is rolled back and recorded, and the voyage sails on in the same process.
        material = {"hello-c1": [self._material_discovery("D-A")]}
        with self.subTest("passing rung"), tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"
            launches: list[str] = []
            calls: list[dict] = []
            banners: list[tuple[str, str]] = []
            rc = self._sail(repo, out, launches, cases="hello,csv-report", findings=material,
                            fix_fn=self._rejecting_fix(calls), banners=banners)
            state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual((rc, state["status"]), (0, "PASS"))
            self.assertEqual(launches, ["hello-c1", "csv-report-c1"])
            self.assertEqual(len(calls), 1)
            hello = state["rungs"][0]
            self.assertEqual(hello["status"], "PASS")
            self.assertEqual([(a["cycle"], (a.get("fix") or {}).get("status")) for a in hello["attempts"]], [(1, "rejected")])
            self.assertEqual([(d["id"], d["status"]) for d in state["open_defects"]], [("D-A", "fix_rejected")])
            self.assertTrue(state["holistic_audit"]["gate_pass"])
            self.assertIn(("FIX_REJECTED", "hello passed; fix rolled back (verification failed at quick_tier) -> advancing"),
                          banners)
            self.assertFalse(any(phase.startswith("HALT") for phase, _ in banners))
            learnings = (Path(state["worktree"]) / "test" / "shiploop_e2e" / "LEARNINGS.md").read_text(encoding="utf-8")
            self.assertIn("## E2E sail hello-c1 fix rolled back (verification rollback; the run passed, the voyage sails on)",
                          learnings)
            self.assertNotIn("halted", learnings)

        with self.subTest("failing rung"), tempfile.TemporaryDirectory() as tmp:
            # As VOYAGE.md says: the voyage halts, and on resume the same cycle runs again.
            got = self._stop_then_resume(Path(tmp).resolve(), dict(
                cases="hello", findings=material, fix="rejected", failing=("hello-c1",)))
            self.assertEqual((got["first"], got["stopped"]["status"]), (1, "HALT_VERIFICATION_RED"))
            self.assertEqual((got["rc"], got["state"]["status"]), (0, "PASS"))
            self.assertEqual(got["launches"], ["hello-c1", "hello-c1", "hello-c2"])
            self.assertEqual(len(got["fixes_after"]), 1)
            hello = got["state"]["rungs"][0]
            self.assertEqual([(a["cycle"], (a.get("fix") or {}).get("status")) for a in hello["attempts"]],
                             [(1, "rejected"), (1, "applied"), (2, None)])
            self.assertEqual(hello["status"], "PASS")
            self.assertTrue(any(p.name.startswith("hello-c1.failed-") for p in (got["out"] / "live").iterdir()))

    def test_fix_record_keeps_every_verification_and_session_and_says_when_it_needed_a_repair(self) -> None:
        def improver(worktree, prompt_text, stage_dir, case, profile, **_kw):
            stage_dir.mkdir(parents=True, exist_ok=True)
            base = _git(worktree, "rev-parse", "HEAD")
            if stage_dir.name == "improve":
                (stage_dir.parent / "fix-plan.md").write_text("# Plan\nHypothesis\n", encoding="utf-8")
                (worktree / "changes" / "shiploop").mkdir(parents=True, exist_ok=True)
                (worktree / "changes" / "shiploop" / "fix.md").write_text("---\nbump: patch\n---\nFix.\n", encoding="utf-8")
            skill = worktree / "skills" / "shiploop" / "SKILL.md"
            skill.write_text(skill.read_text(encoding="utf-8") + f"{stage_dir.name}\n", encoding="utf-8")
            _git(worktree, "add", "skills/shiploop", "changes/shiploop")
            _git(worktree, "commit", "-q", "-m", stage_dir.name)
            return {
                "process": {"status": "exited", "returncode": 0,
                            "elapsed_seconds": 90.0 if stage_dir.name == "improve" else 30.0},
                "report": {"tests": f"{stage_dir.name}: 2 suites OK"},
                "base": base,
                "commits": [_git(worktree, "rev-parse", "HEAD")],
                "changed": ["skills/shiploop/SKILL.md", "changes/shiploop/fix.md"],
                "out_of_scope": [],
                "uncommitted": [],
                "withheld": [],
                "held_out_named": 0,
                "grading": {"changed": []},
            }

        def verifier(results: list[bool]):
            def verify(_worktree, _base_sha, stage_dir, **_kw):
                stage_dir.mkdir(parents=True, exist_ok=True)
                passed = results.pop(0)
                log = stage_dir / "quick_tier.log"
                log.write_text("OK\n" if passed else "FAIL shiploop-lint\n", encoding="utf-8")
                return {"pass": passed, "failed_step": None if passed else "quick_tier", "returncode": 0 if passed else 1,
                        "logs": {"quick_tier": str(log)}, "tail": "" if passed else "FAIL shiploop-lint"}
            return verify

        profile = voyage.sail_roles(_sample_args())["improver"]  # Sail's improver, which its repair session shares
        for name, results in (("repaired and kept", [False, True]), ("repaired and still red", [False, False])):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp).resolve()
                repo, _ = _init_temp_repo(tmp_path)
                out = tmp_path / "campaign"
                launches: list[str] = []
                banners: list[tuple[str, str]] = []
                fix_fn = functools.partial(fixer.apply_fix_cycle, verify_fn=verifier(list(results)), improver_fn=improver)
                # The run fails: a rejected fix halts only a rung whose run did not pass.
                rc = self._sail(repo, out, launches, cases="hello", findings={"hello-c1": [self._material_discovery("D-A")]},
                                fix_fn=fix_fn, banners=banners, failing=("hello-c1",))
                state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
                fix = state["rungs"][0]["attempts"][0]["fix"]
                stage = out / "stages" / "hello-c1" / "nontrivial-fix"
                self.assertEqual(
                    [(v["attempt"], v["pass"], v["failed_step"], v["logs"]["quick_tier"]) for v in fix.get("verifications") or []],
                    [(1, False, "quick_tier", str(stage / "verify-1" / "quick_tier.log")),
                     (2, results[1], None if results[1] else "quick_tier", str(stage / "verify-2" / "quick_tier.log"))],
                    "the fix record does not keep each verification")
                self.assertEqual(
                    [(s["role"], s["folder"], s["host"], s["model"], s["minutes"], s["reported_tests"])
                     for s in fix.get("sessions") or []],
                    [("improver", str(stage / "improve"), profile["host"], profile["model"], 1.5, "improve: 2 suites OK"),
                     ("repair", str(stage / "repair"), profile["host"], profile["model"], 0.5, "repair: 2 suites OK")],
                    "the fix record does not keep each session")
                self.assertEqual(fix["verification"]["pass"], results[1], "the last verification is still where it was")
                wt = Path(state["worktree"])
                if results[1]:
                    self.assertEqual((rc, fix["status"]), (0, "applied"))
                    self.assertIn(("RE_ITERATING", "hello -> cycle 2 (fix: needed a repair, 2 verifications)"), banners)
                    entry = (out / "stages" / "hello-c2" / "learnings-commit.txt").read_text(encoding="utf-8")
                    self.assertIn(f"hello-c1 nontrivial fix {fix['commit']}, needed a repair, 2 verifications", entry)
                else:
                    self.assertEqual((rc, fix["status"]), (1, "rejected"))
                    self.assertIn(("HALT_VERIFICATION_RED",
                                   "verification failed at quick_tier (fix: needed a repair, 2 verifications)"), banners)
                    entry = (out / "stages" / "hello-c1" / "rollback-learnings-commit.txt").read_text(encoding="utf-8")
                    self.assertIn("- Fix attempts: needed a repair, 2 verifications", entry)
                self.assertIn("needed a repair, 2 verifications",
                              (wt / "test" / "shiploop_e2e" / "LEARNINGS.md").read_text(encoding="utf-8"))


class AutopilotDeliveryTests(unittest.TestCase):
    def test_delivery_dirty_main_foreign_change_merge_and_host_refresh_split(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, remote_bare = _init_temp_repo(tmp_path, with_remote=True)
            assert remote_bare is not None

            # Dirty main refuses without mutating
            (repo / "stray.txt").write_text("dirty\n", encoding="utf-8")
            wt, branch = git_ops.create_worktree(repo, "dlv1")
            res_dirty = delivery.deliver_voyage(repo_root=repo, worktree=wt, branch=branch)
            self.assertEqual(res_dirty["status"], "blocked")
            self.assertIn("dirty", res_dirty["error"])
            (repo / "stray.txt").unlink()

            # Make a ShipLoop fix commit on wt
            (wt / "skills" / "shiploop" / "SKILL.md").write_text("# improved\n", encoding="utf-8")
            _git(wt, "add", "skills/shiploop/SKILL.md")
            _git(wt, "commit", "-q", "-m", "fix(shiploop): improve")

            # Simulate non-conflicting upstream commit in README.md on origin/main
            other = tmp_path / "other"
            _git(tmp_path, "clone", "-q", str(remote_bare), str(other))
            _git(other, "config", "user.name", "Other")
            _git(other, "config", "user.email", "other@example.invalid")
            (other / "README.md").write_text("upstream docs\n", encoding="utf-8")
            _git(other, "add", "README.md")
            _git(other, "commit", "-q", "-m", "docs: upstream")
            _git(other, "push", "-q", "origin", "main")

            # Test non-conflicting merge + ff-only main + release-push host refresh deferred
            def fake_run_cmd(argv, *, cwd, timeout=1800):
                cmd_str = " ".join(argv)
                if "scripts/release-push.py" in cmd_str:
                    # Simulate pushing to origin/main succeeded, then host refresh failed
                    _git(repo, "push", "-q", "origin", "main")
                    return subprocess.CompletedProcess(
                        argv, 1, stdout="", stderr="host refresh failed after push:\nCodex live lock"
                    )
                return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, check=False)

            with mock.patch.object(delivery, "_run_cmd", side_effect=fake_run_cmd):
                res_ok = delivery.deliver_voyage(repo_root=repo, worktree=wt, branch=branch)
            self.assertEqual(res_ok["status"], "PUSHED_REFRESH_DEFERRED", res_ok)
            self.assertTrue(res_ok["push_succeeded"])
            self.assertFalse(res_ok["refresh_succeeded"])
            self.assertEqual(res_ok["followup_command"], "python3 scripts/release-refresh.py")

            # Foreign change in skills/shiploop/ on origin/main halts without rebase
            wt2, branch2 = git_ops.create_worktree(repo, "dlv2")
            _git(other, "pull", "--ff-only", "-q", "origin", "main")
            (other / "skills" / "shiploop").mkdir(parents=True, exist_ok=True)
            (other / "skills" / "shiploop" / "SKILL.md").write_text("# foreign\n", encoding="utf-8")
            _git(other, "add", "skills/shiploop/SKILL.md")
            _git(other, "commit", "-q", "-m", "feat: foreign shiploop")
            _git(other, "push", "-q", "origin", "main")
            res_foreign = delivery.deliver_voyage(repo_root=repo, worktree=wt2, branch=branch2)
            self.assertEqual(res_foreign["status"], "blocked")
            self.assertIn("skills/shiploop/", res_foreign["error"])

    def test_delivery_boundary_failure_leaves_root_main_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path, with_remote=True)
            main_before = _git(repo, "rev-parse", "HEAD")
            wt, branch = git_ops.create_worktree(repo, "dlvfail")
            (wt / "skills" / "shiploop" / "SKILL.md").write_text("# unmerged\n", encoding="utf-8")
            _git(wt, "add", "skills/shiploop/SKILL.md")
            _git(wt, "commit", "-q", "-m", "fix(shiploop): unnoted")

            def fake_run_cmd(argv, *, cwd, timeout=1800):
                if "check-release-boundary.py" in " ".join(argv):
                    return subprocess.CompletedProcess(argv, 1, stdout="", stderr="missing change note")
                return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, check=False)

            with mock.patch.object(delivery, "_run_cmd", side_effect=fake_run_cmd):
                res = delivery.deliver_voyage(repo_root=repo, worktree=wt, branch=branch)
            self.assertEqual(res["status"], "blocked")
            self.assertIn("missing change note", res["error"])
            self.assertEqual(_git(repo, "rev-parse", "HEAD"), main_before)


class Cycle1RegressionTests(unittest.TestCase):
    def test_write_voyage_artifacts_scrubs_safely_and_renders_html_sections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            state = {
                "campaign_id": "reg-report",
                "status": "DELIVERED",
                "worktree": "/tmp/wt",
                "branch": "sail/reg-report",
                "base_sha": "abc1234",
                "hub_url": "http://127.0.0.1:41234",
                "accessToken": 12345,
                "nested": [
                    {
                        "refreshToken": None,
                        "ok": True,
                        "secret": "accessToken=topsecret-abc",
                    }
                ],
                "rungs": [],
                "confirmation_smoke": {
                    "case": "hello",
                    "pass": True,
                    "run_dir": "/tmp/run/hello-confirm-c1",
                    "learnings_commit": "deadbeef",
                },
                "delivery": {
                    "status": "PUSHED_REFRESH_DEFERRED",
                    "followup_command": "python3 scripts/release-refresh.py",
                    "error": "needs <manual> refresh",
                },
            }
            report.write_voyage_artifacts(out, state)
            parsed = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual(parsed["accessToken"], 12345)
            self.assertIsNone(parsed["nested"][0]["refreshToken"])
            self.assertIs(parsed["nested"][0]["ok"], True)
            self.assertEqual(parsed["nested"][0]["secret"], "accessToken=[redacted]")
            html_text = (out / "voyage-summary.html").read_text(encoding="utf-8")
            self.assertIn("Final Confirmation Smoke", html_text)
            self.assertIn("hello-confirm-c1", html_text)
            self.assertIn("Autopilot Delivery", html_text)
            self.assertIn("PUSHED_REFRESH_DEFERRED", html_text)
            self.assertIn("python3 scripts/release-refresh.py", html_text)
            self.assertIn("needs &lt;manual&gt; refresh", html_text)

    def test_report_shows_interrupted_fix_rollback(self) -> None:
        pre_sha = "0123456789abcdef0123456789abcdef01234567"
        ref = "refs/shiploop-sail/rep-int/checkers-interrupted-c3"
        patch = "/runs/stages/checkers-c3/interrupted-fix/rejected.patch"
        state = {
            "campaign_id": "rep-int",
            "status": "RUNNING",
            "rungs": [{
                "case": "checkers",
                "role": "case",
                "status": "FAIL",
                "attempts": [{
                    "cycle": 3,
                    "pass": True,
                    "run_dir": "/runs/live/checkers-c3",
                    "learnings_commit": "746161abf",
                    "triage": {"action": "NON_TRIVIAL_REITERATE"},
                    "fix": None,
                    "interrupted_fix": {"pre_fix_sha": pre_sha, "ref": ref, "patch": patch},
                }],
            }],
        }
        self.assertIn(
            f"  - Interrupted fix rolled back to `{pre_sha}` (ref=`{ref}`, patch=`{patch}`)",
            report.render_voyage_markdown(state).splitlines(),
        )
        self.assertIn(f"interrupted fix rolled back to {pre_sha}: ref {ref}, patch {patch}", report.render_voyage_html(state))

    def test_git_ops_unique_evidence_collision_and_dirty_on_commit_rejected_patch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            base_sha = _git(repo, "rev-parse", "HEAD")

            run_dir = tmp_path / "run"
            exp_dir = run_dir / "review-export"
            exp_dir.mkdir(parents=True)
            bundle = json.dumps({"docs": {"runs": {"hello-run": {"ok": True}}}})
            (exp_dir / "review-export.json").write_text(bundle, encoding="utf-8")

            p1 = git_ops.unique_evidence_path(repo, run_dir, cycle=1, short_sha="abcdef123456")
            p2 = git_ops.unique_evidence_path(repo, run_dir, cycle=1, short_sha="abcdef123456")
            self.assertEqual(p1, "test/shiploop_e2e/evidence/hello-run-c1-abcdef123456.json")
            self.assertEqual(p2, "test/shiploop_e2e/evidence/hello-run-c1-abcdef123456-2.json")
            self.assertTrue((repo / p1).is_file())
            self.assertTrue((repo / p2).is_file())

            # Pinning a committed fix plus dirty tracked edits preserves both in rejected.patch.
            wt, _ = git_ops.create_worktree(repo, "reg-pin")
            (wt / "skills" / "shiploop" / "SKILL.md").write_text("# committed fix\n", encoding="utf-8")
            _git(wt, "add", "skills/shiploop/SKILL.md")
            _git(wt, "commit", "-q", "-m", "fix: committed part")
            commit_sha = _git(wt, "rev-parse", "HEAD")
            (wt / "skills" / "shiploop" / "SKILL.md").write_text("# dirty on commit\n", encoding="utf-8")

            pinned = git_ops.pin_rejected_commit(
                wt,
                campaign_id="reg-pin",
                case="hello",
                cycle=1,
                base_sha=base_sha,
                commit_sha=commit_sha,
                stage=tmp_path / "pin-stage",
            )
            self.assertEqual(pinned["ref"], "refs/shiploop-sail/reg-pin/hello-c1")
            patch_text = Path(pinned["patch"]).read_text(encoding="utf-8")
            self.assertIn("# dirty on commit", patch_text)
            self.assertEqual(_git(wt, "rev-parse", "HEAD"), base_sha)

    def test_invalid_assessment_halts_instead_of_advancing(self) -> None:
        helper = MockedVoyageFlowTests()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"

            def fake_sub(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                rdir = Path(cmd[cmd.index("--output") + 1])
                helper._write_fake_run_result(rdir, case, passed=True)
                return 0

            def bad_review(_run_dir, **_kwargs):
                return {"status": "invalid", "validity": {"status": "invalid", "reasons": ["bad json"]}}

            def bad_judge(_run_dir, _rev, **_kwargs):
                return {"status": "invalid", "validity": {"status": "invalid", "reasons": ["missing"]}}

            delivered: list[dict] = []
            args = _sample_args(cases="hello,csv-report", output=out, autopilot=True)
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc = voyage.run_voyage(
                    args,
                    repo_root=repo,
                    run_subprocess_fn=fake_sub,
                    review_fn=bad_review,
                    judge_fn=bad_judge,
                    fix_fn=lambda *_a, **_k: {"status": "applied"},
                    deliver_fn=lambda **kw: (delivered.append(kw) or {"status": "DELIVERED"}),
                    hub_start_fn=lambda *a, **k: "http://127.0.0.1:44444",
                    hub_stop_fn=lambda *a, **k: True,
                    open_url_fn=lambda *a, **k: (True, ""),
                )
            self.assertEqual(rc, 1)
            self.assertEqual(delivered, [])
            state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["status"], "HALT_ASSESSMENT_INVALID")
            self.assertEqual(state["rungs"][0]["status"], "HALT_ASSESSMENT_INVALID")
            self.assertEqual(state["passed_run_dirs"], {})

    def test_unexpected_exception_persists_halt_error_in_voyage_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"

            def exploding_sub(*_args, **_kwargs):
                raise RuntimeError("boom accessToken=secret123")

            args = _sample_args(cases="hello", output=out, autopilot=False)
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                with self.assertRaisesRegex(RuntimeError, "boom"):
                    voyage.run_voyage(
                        args,
                        repo_root=repo,
                        run_subprocess_fn=exploding_sub,
                        hub_start_fn=lambda *a, **k: "http://127.0.0.1:44444",
                        hub_stop_fn=lambda *a, **k: True,
                        open_url_fn=lambda *a, **k: (True, ""),
                    )
            state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["status"], "HALT_ERROR")
            self.assertIn("RuntimeError: boom", state["stop_reason"])
            self.assertIn("[redacted]", state["stop_reason"])

    def test_unmocked_package_build_helpers_handle_absent_and_existing_dest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            v_build = tmp_path / "nested" / "v-build"
            f_build = tmp_path / "nested" / "f-build"

            # Neither directory exists initially; build-packages.py requires a non-existent destination.
            v_plugin = voyage._build_worktree_plugin(ROOT, v_build)
            self.assertTrue((v_plugin / "skills" / "shiploop" / "SKILL.md").is_file())
            f_plugin = fixer._build_plugin(ROOT, f_build)
            self.assertTrue((f_plugin / "skills" / "shiploop" / "SKILL.md").is_file())

            # Rebuilding into pre-existing destinations should clear them first instead of colliding.
            (v_build / "stale.txt").write_text("stale\n", encoding="utf-8")
            (f_build / "stale.txt").write_text("stale\n", encoding="utf-8")
            v_plugin_2 = voyage._build_worktree_plugin(ROOT, v_build)
            f_plugin_2 = fixer._build_plugin(ROOT, f_build)
            self.assertFalse((v_build / "stale.txt").exists())
            self.assertFalse((f_build / "stale.txt").exists())
            self.assertTrue((v_plugin_2 / "skills" / "shiploop" / "SKILL.md").is_file())
            self.assertTrue((f_plugin_2 / "skills" / "shiploop" / "SKILL.md").is_file())

    def test_improver_and_repair_prompts_use_list_instead_of_bare_run_all_while_withheld(self) -> None:
        import iterate as iterate_mod  # noqa: PLC0415

        # The trivial fix's prompt is gone with the trivial fix; the three prompts left keep the rule.
        self.assertFalse(hasattr(fixer, "trivial_fix_prompt"))
        prompts = [
            fixer.nontrivial_fix_prompt(Path("/wt"), [], "deadbeef", Path("/stage/fix-plan.md")),
            fixer.repair_prompt(Path("/wt"), "deadbeef", "quick_tier", "tail"),
            iterate_mod.improver_prompt(Path("/wt"), [], "deadbeef"),
        ]
        for idx, text in enumerate(prompts):
            with self.subTest(prompt_index=idx):
                self.assertIn("--changed-from deadbeef --list", text)
                self.assertIn("--list", text)
                self.assertRegex(text.lower(), r"withheld|unlinked")
                self.assertRegex(text.lower(), r"git ls-files|missing")
                self.assertRegex(text.lower(), r"sequentially|serially")
                self.assertRegex(text.lower(), r"1-4|focused")

    def test_default_cycle_and_fix_caps_are_infinite_loop_guards(self) -> None:
        default_args = voyage.parse_args([])
        self.assertEqual(default_args.max_cycles_per_rung, 100)
        self.assertEqual(default_args.max_total_fixes, 500)
        custom_args = voyage.parse_args(["--max-cycles-per-rung", "4", "--max-total-fixes", "9"])
        self.assertEqual(custom_args.max_cycles_per_rung, 4)
        self.assertEqual(custom_args.max_total_fixes, 9)


class ForensicAndHolisticTests(unittest.TestCase):
    FAKE_SYMPTOM = MockedVoyageFlowTests.FAKE_SYMPTOM

    def _write_fake_run_result(self, rung_dir: Path, case: str, *, passed: bool, invoked: bool = True, plugin: bool = True) -> None:
        """A finished fake run whose ShipLoop trace names FAKE_SYMPTOM once in a cycle-1 run and not after."""
        rung_dir.mkdir(parents=True, exist_ok=True)
        (rung_dir / "work" / ".git").mkdir(parents=True, exist_ok=True)
        (rung_dir / "review-export").mkdir(parents=True, exist_ok=True)
        (rung_dir / "review-export" / "review-export.json").write_text(
            json.dumps({"docs": {"runs": {f"{case}-key": {"ok": True}}}}),
            encoding="utf-8",
        )
        engine = rung_dir / "engine"
        engine.mkdir(exist_ok=True)
        refusal = json.dumps({"verb": "check", "exit": 2, "error": self.FAKE_SYMPTOM})
        (engine / "trace.jsonl").write_text(refusal + "\n" if rung_dir.name.endswith("-c1") else "", encoding="utf-8")
        res = {
            "case": case,
            "pass": passed,
            "host": "antigravity",
            "model": "gemini-pro-orchestrator-neon",
            "effort": None,
            "invoked": {"pass": invoked},
            "plugin": {"pass": plugin},
            "process": {"status": "exited", "returncode": 0, "elapsed_seconds": 1.2},
            "shiploop": {"status": "done", "stage": "handoff", "report_html": "report.html", "run_dir": str(engine)},
            "cli": {"num_turns": 3, "cost_usd": 0.01},
            "checks": [{"command": "true", "pass": passed}],
        }
        (rung_dir / "result.json").write_text(json.dumps(res), encoding="utf-8")

    def _discovery(
        self,
        fid: str,
        *,
        materiality: str = "material",
        target: str = "shiploop",
        disposition: str = "implement",
        implementation_eligible: bool = True,
        files: list[str] | None = None,
        relationship: str = "supports",
    ) -> dict:
        return {
            "id": fid,
            "title": f"Finding {fid}",
            "evidence": [{"reference": "metrics.json", "observation": "o", "interpretation": "i"}],
            "mission_anchor": {
                "clause_id": "S-1",
                "relationship": relationship,
                "challenge": "why" if relationship == "challenges" else "",
            },
            "materiality": materiality,
            "confidence": "high",
            "potential_impact": "high" if materiality == "material" else "low",
            "alternatives": ["alt"],
            "next_experiment": "check",
            "target": target,
            "files": files if files is not None else (["skills/shiploop/SKILL.md"] if target == "shiploop" else []),
            "proposal": "patch",
            "implementation_eligible": implementation_eligible,
            "proposed_disposition": disposition,
            "symptom": {"trace": self.FAKE_SYMPTOM},
        }

    def test_dossier_3_tier_signals_and_zero_false_positives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # 1. Clean baseline run (hello-style: no JS, Antigravity unmeasured keys, mutation 'no run rows', stops == 1)
            clean_dir = tmp_path / "clean-hello"
            clean_engine = clean_dir / "work" / ".shiploop-runs" / "r1" / "run"
            clean_engine.mkdir(parents=True)
            (clean_engine / "state.md").write_text("# Run state\n\n```shiploop-state\n{\"status\": \"done\"}\n```\n", encoding="utf-8")
            _git(clean_dir / "work", "init", "-b", "main")
            _git(clean_dir / "work", "config", "user.name", "T")
            _git(clean_dir / "work", "config", "user.email", "t@example.invalid")
            (clean_dir / "work" / ".gitignore").write_text(".shiploop-runs/\n", encoding="utf-8")
            (clean_dir / "work" / "hello.py").write_text("print('hi')\n", encoding="utf-8")
            _git(clean_dir / "work", "add", ".gitignore", "hello.py")
            _git(clean_dir / "work", "commit", "-q", "-m", "init")
            clean_res = {
                "case": "hello",
                "pass": True,
                "shiploop": {"status": "done"},
                "quality": {"observed": False, "mutation": {"observed": False}},
            }
            clean_metrics = {
                "turns": 5,
                "run_trace": {"covers": True, "crashed": 0, "stops": 1},
                "fidelity": {
                    "end_state": {"status": "done", "unverified": {"entries": 0}},
                    "edits": {"script_owned": []},
                    "refusals": {"repeated": 0},
                    "validation": {"by_suite": {"regression": {"zero_ran": 0, "counts_null": 0, "runs": 1}}},
                },
                "dodges": {"plans": 1, "dodges": 0, "undisposed_mutants": 0},
                "delta": {"regression": {"issues": [{"locator": "quality.mutation", "reason": "no run rows"}]}},
                "unmeasured": {"window_tokens": True, "compactions": True},
                "shiploop_failures": [],
            }
            clean_dos = dossier_mod.build_dossier(clean_dir, clean_res, clean_metrics, case_spec={"checks": ["true"]})
            self.assertEqual(Path(clean_dos["engine_run_dir"]).resolve(), clean_engine.resolve())
            self.assertEqual(clean_dos["hard_invariant_ids"], [])
            self.assertEqual(clean_dos["required_accounting_ids"], [])
            self.assertTrue((clean_dir / "anomaly-dossier.json").is_file())
            self.assertTrue((clean_dir / "anomaly-dossier.md").is_file())

            # 2. Rich anomaly run (script edit + dirty/junk work/ + >=30 line <script> + silent reset + trace stops != 1)
            bad_dir = tmp_path / "anomalous-js"
            engine_run = bad_dir / "work" / ".shiploop-runs" / "r2" / "run"
            engine_run.mkdir(parents=True)
            _git(bad_dir / "work", "init", "-b", "main")
            _git(bad_dir / "work", "config", "user.name", "T")
            _git(bad_dir / "work", "config", "user.email", "t@example.invalid")
            (bad_dir / "work" / "src").mkdir()
            (bad_dir / "work" / "coverage").mkdir()
            (bad_dir / "work" / "coverage" / "cov.json").write_text("{}\n", encoding="utf-8")
            script_lines = "\n".join(f"const x{i} = {i};" for i in range(35))
            (bad_dir / "work" / "src" / "page.js").write_text(f"export const html = `<script>\n{script_lines}\n</script>`;\n", encoding="utf-8")
            _git(bad_dir / "work", "add", ".")
            _git(bad_dir / "work", "commit", "-q", "-m", "init js")
            (bad_dir / "work" / "untracked.tmp").write_text("dirty\n", encoding="utf-8")
            bad_res = {
                "case": "checkers",
                "pass": True,
                "quality": {"observed": True, "mutation": {"observed": True, "ratio": 0.42, "loaded_ratio": 0.42, "killed": 21, "sites": 50}},
            }
            bad_metrics = {
                "turns": 20,
                "run_trace": {"covers": True, "crashed": 0, "stops": 2},
                "fidelity": {
                    "end_state": {"status": "done", "unverified": {"entries": 0}},
                    "edits": {"script_owned": [{"event": 3, "form": "write", "target": ".shiploop/state.md"}]},
                    "refusals": {"repeated": 0},
                    "validation": {"by_suite": {}},
                },
                "dodges": {"plans": 1, "dodges": 0, "undisposed_mutants": 0},
                "inferred_context_resets": [{"event": 8, "before": 50000, "after": 8000}],
                "stages": [{"stage": "implement", "turns": 12}],
            }
            bad_dos = dossier_mod.build_dossier(bad_dir, bad_res, bad_metrics, case_spec={"quality": {"mutation": True}})
            by_id = {s["signal_id"]: s for s in bad_dos["signals"]}
            self.assertIn("SIG-OWNERSHIP-SCRIPT-EDIT", bad_dos["hard_invariant_ids"])
            self.assertIn("SIG-WORK-HYGIENE", bad_dos["required_accounting_ids"])
            self.assertIn("SIG-QUALITY-LOW-MUTATION", bad_dos["required_accounting_ids"])
            self.assertIn("SIG-TRACE-ABNORMAL-STOPS", bad_dos["required_accounting_ids"])
            self.assertEqual(by_id["SIG-QUALITY-EMBEDDED-SCRIPT-UNMUTATED"]["tier"], "medium")
            self.assertEqual(by_id["SIG-CONTEXT-SILENT-RESET"]["tier"], "medium")
            self.assertEqual(by_id["SIG-EFFICIENCY-COSTLY-STAGES"]["tier"], "info")

    def test_prejudge_retry_blocks_incomplete_accounting_and_halts_on_exhaustion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)

            def write_anomalous_run(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                rdir = Path(cmd[cmd.index("--output") + 1])
                self._write_fake_run_result(rdir, case, passed=True)
                (rdir / "metrics.json").write_text(json.dumps({
                    "turns": 4,
                    "run_trace": {"covers": True, "crashed": 0, "stops": 1},
                    "fidelity": {
                        "end_state": {"status": "done", "unverified": {"entries": 0}},
                        "edits": {"script_owned": [{"event": 1, "form": "write", "target": ".shiploop/state.md"}]},
                        "refusals": {"repeated": 0},
                        "validation": {"by_suite": {}},
                    },
                    "dodges": {"plans": 1, "dodges": 0, "undisposed_mutants": 0},
                }), encoding="utf-8")
                return 0

            # 1. First review tries to dismiss hard_invariant as benign (retry must NOT invoke judge_fn); second accounts properly
            out1 = tmp_path / "camp-retry"
            rev_calls = 0
            judge_calls = 0
            seen_rev_ids: list[str | None] = []

            def fake_rev_recover(run_dir, *, dossier=None, assessment_id=None, **_k):
                nonlocal rev_calls
                rev_calls += 1
                self.assertIsNotNone(dossier)
                self.assertIn("SIG-OWNERSHIP-SCRIPT-EDIT", dossier["hard_invariant_ids"])
                if rev_calls == 1:
                    r = _make_v2_review([])
                    r["signal_accounting"] = [{
                        "signal_id": "SIG-OWNERSHIP-SCRIPT-EDIT",
                        "disposition": "benign",
                        "discovery_id": None,
                        "reason": "no big deal",
                    }]
                    seen_rev_ids.append(assessment_id)
                    return r
                minor_deferred = self._discovery(
                    "D-min",
                    materiality="minor",
                    disposition="defer",
                    implementation_eligible=False,
                )
                r = _make_v2_review([minor_deferred])
                r["signal_accounting"] = [{
                    "signal_id": "SIG-OWNERSHIP-SCRIPT-EDIT",
                    "disposition": "expected_gate_catch",
                    "discovery_id": None,
                    "reason": "hook blocked write",
                }]
                seen_rev_ids.append(assessment_id)
                return r

            def fake_judge_recover(_d, rev, **_k):
                nonlocal judge_calls
                judge_calls += 1
                return _make_verdict(rev, [{
                    "id": "D-min",
                    "status": "supported",
                    "reason": "deferred minor note",
                    "evidence": ["metrics.json"],
                    "disposition": "defer",
                }])

            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                # Force fail on holistic because PASS rung still has unresolved hard_invariant?
                # Wait: test expected_gate_catch first on holistic in its own test; here verify pre-judge retry + deferred_minor.
                rc1 = voyage.run_voyage(
                    _sample_args(cases="hello", output=out1),
                    repo_root=repo,
                    run_subprocess_fn=write_anomalous_run,
                    review_fn=fake_rev_recover,
                    judge_fn=fake_judge_recover,
                    hub_start_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rev_calls, 2)
            self.assertEqual(judge_calls, 1)
            self.assertEqual(seen_rev_ids, ["c1-a1", "c1-a2"])
            st1 = json.loads((out1 / "voyage-state.json").read_text())
            self.assertEqual([d["id"] for d in st1["rungs"][0]["attempts"][0]["triage"]["deferred_minor"]], ["D-min"])
            # Note: unresolved hard_invariant on PASS rung ALSO triggers holistic gate here!
            self.assertEqual(st1["status"], "HALT_HOLISTIC_FINDINGS")
            self.assertEqual(rc1, 1)

            # 2. Exhausting retries fails closed to HALT_ASSESSMENT_INVALID without calling judge_fn or adding open_defects
            out2 = tmp_path / "camp-exhaust"
            judge_calls_2 = 0

            def fake_rev_always_bad(_d, **_k):
                # Also tests legacy_discovery_parity_valid: actionable legacy item with 0 material v2 discoveries
                r = _make_v2_review([])
                r["learnings"] = [{"title": "Missed gate", "detail": "broke", "target": "shiploop"}]
                return r

            def fake_judge_never(_d, rev, **_k):
                nonlocal judge_calls_2
                judge_calls_2 += 1
                return _make_verdict(rev, [])

            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc2 = voyage.run_voyage(
                    _sample_args(cases="hello", output=out2),
                    repo_root=repo,
                    run_subprocess_fn=write_anomalous_run,
                    review_fn=fake_rev_always_bad,
                    judge_fn=fake_judge_never,
                    hub_start_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc2, 1)
            self.assertEqual(judge_calls_2, 0)
            st2 = json.loads((out2 / "voyage-state.json").read_text())
            self.assertEqual(st2["status"], "HALT_ASSESSMENT_INVALID")
            self.assertEqual(st2["open_defects"], [])

    def test_resume_pending_fix_recovery_sync_resolution_and_dirty_halt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)

            # Case A: NON_TRIVIAL_REITERATE crash after triage (fix=None) -> resume runs fix_fn with persisted records
            out_a = tmp_path / "camp-pending-nt"
            (out_a / "live").mkdir(parents=True)
            (out_a / "logs").mkdir()
            (out_a / "stages").mkdir()
            wt_a, branch_a = git_ops.create_worktree(repo, "pending-nt")
            pre_sha_a = _git(wt_a, "rev-parse", "HEAD")
            # As triage records an admitted finding: its count on the run that raised it, and its ledger record.
            mat_d = dict(self._discovery("D-pend", materiality="material", disposition="implement"),
                         symptom_count=1, record="rec-123")
            mat_ch = self._discovery(
                "D-chal",
                materiality="material",
                disposition="investigate",
                relationship="challenges",
                implementation_eligible=False,
                files=[],
            )
            pend_triage = {
                "action": triage.NON_TRIVIAL_REITERATE,
                "pass": False,
                "assessment_valid": True,
                "non_trivial": [mat_d],
                "uncounted": [],
                "deferred_minor": [],
                "owner_challenges": [mat_ch],
                "harness": [],
                "disputed": [],
            }
            (out_a / "voyage-state.json").write_text(json.dumps({
                "schema": "sail-shiploop/v1",
                "campaign_id": "pending-nt",
                "status": "HALT_INTERRUPTED",
                "source_label": "cases",
                "source_mode": "checkout",
                "worktree": str(wt_a),
                "branch": branch_a,
                "started_at": "2026-12-01T00:00:00Z",
                "updated_at": "2026-12-01T00:00:00Z",
                "hub_url": None,
                "total_fixes": 0,
                "dirty_fix_since_last_e2e": False,
                "stop_reason": "killed",
                "passed_run_dirs": {},
                "open_defects": [{
                    "id": "D-pend",
                    "case": "hello",
                    "discovered_cycle": 1,
                    "status": "open",
                    "fix_commit": None,
                    "verified_cycle": None,
                }],
                "holistic_audit": None,
                "confirmation_smoke": None,
                "delivery": None,
                "rungs": [{
                    "case": "hello",
                    "role": "gate",
                    "follows": None,
                    "verify_auto_hub": False,
                    "status": "pending",
                    "attempts": [{
                        "cycle": 1,
                        "pass": False,
                        "run_dir": str(out_a / "live" / "hello-c1"),
                        "learning_records": ["rec-123"],
                        "pre_fix_sha": pre_sha_a,
                        "dossier": {"signals": [], "hard_invariant_ids": [], "required_accounting_ids": []},
                        "triage": pend_triage,
                        "fix": None,
                    }],
                }],
            }), encoding="utf-8")

            seen_record_ids = []
            ran_dirs = []

            def fake_sub_a(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                rdir = Path(cmd[cmd.index("--output") + 1])
                ran_dirs.append(rdir.name)
                self._write_fake_run_result(rdir, case, passed=True)
                return 0

            def fake_fix_a(*_a, mode, record_ids, **_k):
                seen_record_ids.append((mode, list(record_ids)))
                return {"status": "applied", "mode": mode, "commit": "abc1234"}

            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc_a = voyage.run_voyage(
                    _sample_args(cases="hello", output=out_a, resume=True),
                    repo_root=repo,
                    run_subprocess_fn=fake_sub_a,
                    review_fn=lambda *_a, **_k: _make_v2_review([mat_ch]),
                    judge_fn=lambda _d, rev, **_k: _make_verdict(rev, [{
                        "id": "D-chal",
                        "status": "supported",
                        "reason": "owner challenge only",
                        "evidence": ["metrics.json"],
                        "disposition": "investigate",
                    }]),
                    fix_fn=fake_fix_a,
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc_a, 0)
            self.assertEqual(seen_record_ids, [("nontrivial", ["rec-123"])])
            self.assertEqual(ran_dirs, ["hello-c2"])
            st_a = json.loads((out_a / "voyage-state.json").read_text())
            self.assertEqual(st_a["status"], "PASS")
            # owner_challenges do not enter open_defects, and D-pend was verified at c2
            self.assertEqual(len(st_a["open_defects"]), 1)
            self.assertEqual(st_a["open_defects"][0]["status"], "verified")
            self.assertEqual(st_a["open_defects"][0]["verified_cycle"], 2)
            self.assertIn("Open Defect Ledger", (out_a / "voyage-log.md").read_text(encoding="utf-8"))

            # Case B: sync_res['shiploop_changed'] + fix no_commit -> resolved_by_sync -> reiterates & passes!
            out_b = tmp_path / "camp-sync-resolved"
            (out_b / "live").mkdir(parents=True)
            (out_b / "logs").mkdir()
            (out_b / "stages").mkdir()
            wt_b, branch_b = git_ops.create_worktree(repo, "sync-resolved")
            pre_sha_b = _git(wt_b, "rev-parse", "HEAD")
            (out_b / "voyage-state.json").write_text(json.dumps({
                "schema": "sail-shiploop/v1",
                "campaign_id": "sync-resolved",
                "status": "HALT_INTERRUPTED",
                "source_label": "cases",
                "source_mode": "checkout",
                "worktree": str(wt_b),
                "branch": branch_b,
                "started_at": "2026-12-01T00:00:00Z",
                "updated_at": "2026-12-01T00:00:00Z",
                "hub_url": None,
                "total_fixes": 0,
                "dirty_fix_since_last_e2e": False,
                "stop_reason": "killed",
                "passed_run_dirs": {},
                "open_defects": [{
                    "id": "D-pend",
                    "case": "hello",
                    "discovered_cycle": 1,
                    "status": "open",
                    "fix_commit": None,
                    "verified_cycle": None,
                }],
                "holistic_audit": None,
                "confirmation_smoke": None,
                "delivery": None,
                "rungs": [{
                    "case": "hello",
                    "role": "gate",
                    "follows": None,
                    "verify_auto_hub": False,
                    "status": "pending",
                    "attempts": [{
                        "cycle": 1,
                        "pass": False,
                        "run_dir": str(out_b / "live" / "hello-c1"),
                        "learning_records": ["rec-123"],
                        "pre_fix_sha": pre_sha_b,
                        "dossier": {"signals": [], "hard_invariant_ids": [], "required_accounting_ids": []},
                        "triage": pend_triage,
                        "fix": None,
                    }],
                }],
            }), encoding="utf-8")
            (repo / "skills" / "shiploop" / "fixed-on-main.txt").write_text("fixed\n", encoding="utf-8")
            _git(repo, "add", "skills/shiploop/fixed-on-main.txt")
            _git(repo, "commit", "-q", "-m", "fix shiploop on main")

            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc_b = voyage.run_voyage(
                    _sample_args(cases="hello", output=out_b, resume=True),
                    repo_root=repo,
                    run_subprocess_fn=fake_sub_a,
                    review_fn=lambda *_a, **_k: _make_v2_review([]),
                    judge_fn=lambda _d, rev, **_k: _make_verdict(rev, []),
                    fix_fn=lambda *_a, **_k: {"status": "no_commit", "mode": "nontrivial", "reason": "already fixed"},
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc_b, 0)
            st_b = json.loads((out_b / "voyage-state.json").read_text())
            self.assertEqual(st_b["rungs"][0]["attempts"][0]["fix"]["status"], "resolved_by_sync")
            self.assertEqual(st_b["status"], "PASS")
            self.assertEqual(st_b["open_defects"][0]["status"], "verified")

            # Case C: unexpected worktree HEAD drift without sync -> HALT_DIRTY_WORKTREE_RESUME
            out_c = tmp_path / "camp-dirty-head"
            (out_c / "live").mkdir(parents=True)
            (out_c / "logs").mkdir()
            (out_c / "stages").mkdir()
            wt_c, branch_c = git_ops.create_worktree(repo, "dirty-head")
            (out_c / "voyage-state.json").write_text(json.dumps({
                "schema": "sail-shiploop/v1",
                "campaign_id": "dirty-head",
                "status": "HALT_INTERRUPTED",
                "source_label": "cases",
                "source_mode": "checkout",
                "worktree": str(wt_c),
                "branch": branch_c,
                "started_at": "2026-12-01T00:00:00Z",
                "updated_at": "2026-12-01T00:00:00Z",
                "hub_url": None,
                "total_fixes": 0,
                "dirty_fix_since_last_e2e": False,
                "stop_reason": "killed",
                "passed_run_dirs": {},
                "open_defects": [],
                "holistic_audit": None,
                "confirmation_smoke": None,
                "delivery": None,
                "rungs": [{
                    "case": "hello",
                    "role": "gate",
                    "follows": None,
                    "verify_auto_hub": False,
                    "status": "pending",
                    "attempts": [{
                        "cycle": 1,
                        "pass": False,
                        "run_dir": str(out_c / "live" / "hello-c1"),
                        "learning_records": [],
                        "pre_fix_sha": "0" * 40,
                        "dossier": {"signals": [], "hard_invariant_ids": [], "required_accounting_ids": []},
                        "triage": pend_triage,
                        "fix": None,
                    }],
                }],
            }), encoding="utf-8")
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc_c = voyage.run_voyage(
                    _sample_args(cases="hello", output=out_c, resume=True),
                    repo_root=repo,
                    run_subprocess_fn=fake_sub_a,
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc_c, 1)
            self.assertEqual(json.loads((out_c / "voyage-state.json").read_text())["status"], "HALT_DIRTY_WORKTREE_RESUME")

            # Case D replaces the recovery of a pending TRIVIAL_DIRECT_FIX (gone with the trivial fix). A voyage stopped
            # after its last rung passed while a ShipLoop change no run has tested waits (a resume merged one, and the
            # rung's fix was then rejected) runs the confirmation smoke on resume; a rejected fix's defect stays recorded.
            out_d, _wt_d = self._passed_voyage_waiting_on_a_smoke(repo, tmp_path / "camp-untested-change")
            ran_dirs.clear()
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc_d = voyage.run_voyage(
                    _sample_args(cases="hello", output=out_d, resume=True),
                    repo_root=repo,
                    run_subprocess_fn=fake_sub_a,
                    review_fn=lambda *_a, **_k: _make_v2_review([]),
                    judge_fn=lambda _d, rev, **_k: _make_verdict(rev, []),
                    fix_fn=fake_fix_a,
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc_d, 0)
            self.assertEqual(ran_dirs, ["hello-confirm-c1"])
            st_d = json.loads((out_d / "voyage-state.json").read_text())
            self.assertEqual(st_d["status"], "PASS")
            self.assertEqual(st_d["open_defects"][0]["status"], "fix_rejected")
            self.assertTrue(st_d["confirmation_smoke"]["pass"])
            self.assertFalse(st_d["dirty_fix_since_last_e2e"])

    def _passed_voyage_waiting_on_a_smoke(self, repo: Path, out: Path) -> tuple[Path, Path]:
        """The state a voyage leaves when its last rung passed, its fix was rejected after a resume merged a ShipLoop
        change, and it stopped before the confirmation smoke that change waits on."""
        (out / "live").mkdir(parents=True)
        (out / "logs").mkdir()
        (out / "stages").mkdir()
        passed_dir = out / "live" / "hello-c1"
        self._write_fake_run_result(passed_dir, "hello", passed=True)
        wt, branch = git_ops.create_worktree(repo, out.name)
        (out / "voyage-state.json").write_text(json.dumps({
            "schema": "sail-shiploop/v1",
            "campaign_id": out.name,
            "status": "HALT_INTERRUPTED",
            "source_label": "cases",
            "source_mode": "checkout",
            "worktree": str(wt),
            "branch": branch,
            "started_at": "2026-12-01T00:00:00Z",
            "updated_at": "2026-12-01T00:00:00Z",
            "hub_url": None,
            "total_fixes": 0,
            "dirty_fix_since_last_e2e": True,
            "stop_reason": "killed",
            "passed_run_dirs": {"hello": str(passed_dir)},
            "open_defects": [{"id": "D-old", "case": "hello", "discovered_cycle": 1, "status": "fix_rejected",
                              "fix_commit": None, "verified_cycle": None}],
            "holistic_audit": None,
            "confirmation_smoke": None,
            "delivery": None,
            "rungs": [{
                "case": "hello", "role": "gate", "follows": None, "verify_auto_hub": False, "status": "PASS",
                "attempts": [{"cycle": 1, "pass": True, "run_dir": str(passed_dir), "learning_records": [],
                              "dossier": {"signals": [], "hard_invariant_ids": [], "required_accounting_ids": []},
                              "triage": {"action": triage.NON_TRIVIAL_REITERATE, "pass": True, "assessment_valid": True,
                                         "non_trivial": [], "uncounted": [], "deferred_minor": [],
                                         "owner_challenges": [], "harness": [], "disputed": []},
                              "fix": {"status": "rejected", "mode": "nontrivial", "reason": "verification failed"}}],
            }],
        }), encoding="utf-8")
        return out, wt

    def test_confirmation_smoke_triage_failure_and_holistic_scorecard_and_seal(self) -> None:
        # Part 1 reached the smoke through a trivial fix on the last rung, which is gone. Given up: that route; the smoke
        # now waits only on a ShipLoop change a resume merged, and a counted material finding on it halts the voyage.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_temp_repo(tmp_path)
            out, _wt = self._passed_voyage_waiting_on_a_smoke(repo, tmp_path / "camp-confirm-fail")

            def fake_sub(cmd, *, cwd, env, log_path, quiet, active_holder):
                case = cmd[cmd.index("--case") + 1]
                rdir = Path(cmd[cmd.index("--output") + 1])
                self._write_fake_run_result(rdir, case, passed=True)
                return 0

            seals_before: list[str] = []
            returned_revs: list[dict] = []

            def fake_rev(run_dir, **_k):
                if run_dir.name == "hello-confirm-c1":
                    r = _make_v2_review([self._discovery("D-conf", materiality="material", disposition="implement")])
                else:
                    r = _make_v2_review([])
                seals_before.append(judge.review_sha256(run_dir, r))
                returned_revs.append(r)
                return r

            def fake_judge(_d, rev, **_k):
                did = (rev.get("discoveries") or [{}])[0].get("id")
                if did:
                    return _make_verdict(rev, [{
                        "id": did,
                        "status": "supported",
                        "reason": "ok",
                        "evidence": ["metrics.json"],
                        "disposition": "implement",
                    }])
                return _make_verdict(rev, [])

            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc = voyage.run_voyage(
                    _sample_args(cases="hello", output=out, resume=True),
                    repo_root=repo,
                    run_subprocess_fn=fake_sub,
                    review_fn=fake_rev,
                    judge_fn=fake_judge,
                    fix_fn=lambda *_a, **_k: self.fail("an improver started on the confirmation smoke"),
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc, 1)
            st = json.loads((out / "voyage-state.json").read_text())
            self.assertEqual(st["status"], "HALT_CONFIRMATION_FAILED")
            self.assertEqual(st["confirmation_smoke"]["action"], triage.NON_TRIVIAL_REITERATE)
            self.assertEqual(len(returned_revs), 1)
            for rev_obj, expected_seal in zip(returned_revs, seals_before):
                self.assertEqual(judge.review_sha256(Path("."), rev_obj), expected_seal)

            # Holistic scorecard & Open Defect Ledger rendering on a PASS campaign + holistic JSON/MD artifacts
            out2 = tmp_path / "camp-holistic-pass"

            def rev_pass(_d, **_k):
                return _make_v2_review([self._discovery("D-def", materiality="minor", disposition="defer", implementation_eligible=False)])

            def jdg_pass(_d, rev, **_k):
                return _make_verdict(rev, [{
                    "id": "D-def",
                    "status": "supported",
                    "reason": "deferred",
                    "evidence": ["metrics.json"],
                    "disposition": "defer",
                }])

            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                rc2 = voyage.run_voyage(
                    _sample_args(cases="hello", output=out2),
                    repo_root=repo,
                    run_subprocess_fn=fake_sub,
                    review_fn=rev_pass,
                    judge_fn=jdg_pass,
                    hub_start_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )
            self.assertEqual(rc2, 0)
            self.assertTrue((out2 / "voyage-holistic-audit.json").is_file())
            self.assertTrue((out2 / "voyage-holistic-audit.md").is_file())
            log_md = (out2 / "voyage-log.md").read_text(encoding="utf-8")
            summary_html = (out2 / "voyage-summary.html").read_text(encoding="utf-8")
            self.assertIn("Holistic Health Scorecard", log_md)
            self.assertIn("Holistic Health Scorecard", summary_html)

            # Direct holistic aggregation check: >=2 rungs triggers escalated_recurring
            synth_dir = tmp_path / "synth-holistic"
            synth_dir.mkdir()
            audit = holistic.build_holistic_audit(
                synth_dir,
                {
                    "campaign_id": "synth",
                    "open_defects": [],
                    "rungs": [
                        {
                            "case": "hello",
                            "status": "PASS",
                            "attempts": [{
                                "cycle": 1,
                                "dossier": {
                                    "signals": [{"signal_id": "SIG-CONTEXT-SILENT-RESET", "tier": "medium"}],
                                    "hard_invariant_ids": [],
                                },
                                "triage": {"deferred_minor": [], "owner_challenges": [], "harness": []},
                            }],
                        },
                        {
                            "case": "battleship",
                            "status": "PASS",
                            "attempts": [{
                                "cycle": 1,
                                "dossier": {
                                    "signals": [{"signal_id": "SIG-CONTEXT-SILENT-RESET", "tier": "medium"}],
                                    "hard_invariant_ids": [],
                                },
                                "triage": {"deferred_minor": [], "owner_challenges": [], "harness": []},
                            }],
                        },
                    ],
                },
            )
            self.assertTrue(audit["gate_pass"])
            self.assertEqual([e["key"] for e in audit["escalated_recurring"]], ["SIG-CONTEXT-SILENT-RESET"])

    def test_verify_auto_hub_gate_with_cases_and_hosted_only_metadata(self):
        catalog = {
            "hello": {"style": "smoke"},
            "battleship": {"style": "web-service"},
            "cloudybot": {"style": "hosted", "platform": "cloud"},
        }
        v_plan = voyages.resolve_voyage_plan(
            cases_arg="hello,battleship", catalog=catalog, verify_auto_hub_gate=True,
        )
        self.assertTrue(v_plan["verify_auto_hub_gate"])
        self.assertEqual([(r["case"], r["verify_auto_hub"]) for r in v_plan["rungs"]],
                         [("hello", True), ("battleship", False)])

        l_plan = ladder.resolve_suite_plan(
            cases_arg="hello,battleship", catalog=catalog, verify_auto_hub_gate=True,
        )
        self.assertTrue(l_plan["verify_auto_hub_gate"])
        self.assertEqual([(r["case"], r["verify_auto_hub"]) for r in l_plan["rungs"]],
                         [("hello", True), ("battleship", False)])

        hosted_only = voyages.resolve_voyage_plan(
            include_hosted=["cloudybot"], catalog=catalog, verify_auto_hub_gate=True,
        )
        self.assertFalse(hosted_only["verify_auto_hub_gate"])
        self.assertFalse(hosted_only["rungs"][0]["verify_auto_hub"])

    def test_dossier_classifies_clipped_until_loop_and_fixer_extracts_early_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            events_path = Path(tmp) / "events.jsonl"
            lines = [
                json.dumps({
                    "type": "tool_call",
                    "toolCallId": "c1",
                    "rawInput": {"CommandLine": "python3 /tmp/shiploop check --run-dir /tmp/r && python3"},
                }),
                json.dumps({
                    "type": "tool_call_update",
                    "toolCallId": "c1",
                    "rawOutput": {
                        "truncated": True,
                        "output_for_prompt": '{"status":"active","state_file":"/tmp/s.json","conditions":{"exit":"e"}} ... [truncated]',
                    },
                }),
                json.dumps({
                    "type": "tool_call",
                    "toolCallId": "c2",
                    "rawInput": {"command": "python3 /tmp/shiploop check --run-dir /tmp/r"},
                }),
                json.dumps({
                    "type": "tool_call_update",
                    "toolCallId": "c2",
                    "rawOutput": {
                        "truncated": True,
                        "output_for_prompt": '{"done_argv":["py","until_loop_ephemeral.py","done"],"report_schema":{"type":"object"}}',
                    },
                }),
            ]
            events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            total, counts, _samples = dossier_mod._classify_truncations(Path(tmp))
            self.assertEqual(total, 2)
            self.assertEqual(counts, {"until_loop": 2})

        big_log = (
            "==> [shiploop] lint\n"
            + "\n".join(f"noise line {i}" for i in range(60))
            + "\nERROR: test_socket_timeout (__main__.T)\n"
            + "Traceback (most recent call last):\n"
            + "AssertionError: boom\n"
            + "\n".join(f"OK   passing-suite-{i} ({i}.0s)" for i in range(90))
            + "\nFAIL shiploop.lint\n"
        )
        digest = fixer._extract_failure_digest(big_log, max_chars=4000)
        self.assertLessEqual(len(digest), 4000)
        self.assertIn("ERROR: test_socket_timeout", digest)
        self.assertIn("FAIL shiploop.lint", digest)

    def test_failure_digest_names_every_failing_suite_of_eight(self):
        def failing_suite(n: int) -> list[str]:
            return ["." * 60, "=" * 70, f"ERROR: test_case_{n} (__main__.SuiteTests.test_case_{n})", "-" * 70,
                    "Traceback (most recent call last):",
                    *[f'  File "/work/test/suite-{n}.test.py", line {100 + k}, in helper_{k}' for k in range(8)],
                    f"AssertionError: expected value {n} to equal something long " + "x" * 80, "",
                    "-" * 70, "Ran 40 tests in 3.2s", "", "FAILED (errors=1)", f"FAIL suite-{n}"]

        lines = [line for n in range(8) for line in failing_suite(n)]
        for n in range(12):
            lines += ["." * 20, "-" * 70, f"Ran {n + 3} tests in 1.0s", "", "OK"]
        log = "\n".join([*lines, "run-all.sh: FAILED"]) + "\n"
        self.assertGreater(len(log), 4000)

        digest = fixer._extract_failure_digest(log)
        dropped = [n for n in range(8) if f"FAIL suite-{n}\n" not in digest + "\n" or f"ERROR: test_case_{n} (" not in digest]
        self.assertEqual(dropped, [], "the digest left failing suites out without a word")
        self.assertLessEqual(len(digest), 4000, "the digest outgrew its old bound for eight names")
        self.assertRegex(digest, r"\.\.\. \d+ more lines? of failure output (?:is|are) not shown")

        log_path = Path("/campaign/stages/hello-c1/nontrivial-fix/verify-1/quick_tier.log")
        self.assertIn(f"the whole log is {log_path}", fixer._extract_failure_digest(log, log_path=log_path))

        # The repair prompt carries the digest whole: only failing names take it past 4,000 characters.
        names = "".join(f"FAIL suite-{n}\n" for n in range(500))
        self.assertIn(names, fixer.repair_prompt(Path("/wt"), "deadbeef", "quick_tier", names))


class FixRuleRecordTests(unittest.TestCase):
    """What the fix rule's records say: the closing audit's rows, a fix's attempts and reruns, the dossier's low-mutation
    title, and the symptom the reviewer and the judge are asked for."""

    @staticmethod
    def _cycle(campaign: Path, name: str, *, script_edits: int, mutation: dict | None = None) -> dict:
        run_dir = campaign / "live" / name
        run_dir.mkdir(parents=True)
        result = {"case": "battleship", "pass": True, "quality": {"mutation": mutation or {"observed": False}}}
        (run_dir / "result.json").write_text(json.dumps(result), encoding="utf-8")
        edits = [{"event": 7, "tool": "Edit", "form": "edit", "target": ".shiploop-runs/run/state.json"}] * script_edits
        (run_dir / "metrics.json").write_text(json.dumps({"fidelity": {"edits": {"script_owned": edits}}}), encoding="utf-8")
        return {"cycle": int(name.rsplit("-c", 1)[1]), "run_dir": str(run_dir)}

    def test_the_closing_audit_reads_every_cycle_and_names_the_scoring_rule_beside_each_ratio(self) -> None:
        mutation = {"observed": True, "operator_id": "js-3", "ratio": 0.5036, "loaded_ratio": 0.8313}
        with tempfile.TemporaryDirectory() as tmp:
            campaign = Path(tmp)
            state = {"campaign_id": "c", "open_defects": [], "rungs": [{
                "case": "battleship", "status": "PASS",
                "attempts": [self._cycle(campaign, "battleship-c1", script_edits=1),
                             self._cycle(campaign, "battleship-c2", script_edits=0, mutation=mutation)]}]}
            audit = holistic.build_holistic_audit(campaign, state)
            # Before: one row per rung, from its last cycle, so the first cycle's script edit was not in the audit.
            self.assertEqual([(r["case"], r["cycle"], r["script_edits"], r["mutation_operator_id"]) for r in audit["rung_health"]],
                             [("battleship", 1, 1, None), ("battleship", 2, 0, "js-3")])
            state["holistic_audit"] = audit
            log_md = report.render_voyage_markdown(state)
            summary_html = report.render_voyage_html(state)
            for text in (log_md, summary_html):
                self.assertIn("0.5036 (js-3)", text)
                self.assertIn("0.8313 (js-3)", text)
            self.assertIn("`battleship` c1: status=PASS", log_md)
            self.assertIn("script_edits=1", log_md)

    @staticmethod
    def _worktree_whose_quick_tier_fails(root: Path, times: int) -> tuple[Path, Path]:
        """A worktree whose quick tier fails its first ``times`` runs (counted in a file) and whose stage suite passes."""
        worktree = root / "wt"
        (worktree / "test" / "shiploop_e2e" / "stage_suite").mkdir(parents=True)
        runs = root / "quick-tier-runs"
        (worktree / "test" / "run-all.sh").write_text(
            "#!/usr/bin/env bash\n"
            f"n=$(( $(cat {shlex.quote(str(runs))} 2>/dev/null || echo 0) + 1 ))\n"
            f"echo \"$n\" > {shlex.quote(str(runs))}\n"
            f"if [ \"$n\" -le {times} ]; then echo 'FAIL shiploop-flaky'; exit 1; fi\n"
            "echo OK\n",
            encoding="utf-8",
        )
        (worktree / "test" / "shiploop_e2e" / "stage_suite" / "stages.py").write_text(
            "import sys\nprint(sys.argv[1], 'ok')\n", encoding="utf-8")
        return worktree, runs

    def test_a_red_step_runs_once_more_before_a_repair_starts_and_the_record_says_so(self) -> None:
        scenarios = {
            "red once": dict(times=1, stop=False, passed=True, runs=2, reruns=[("quick_tier", True)]),
            "red twice": dict(times=9, stop=False, passed=False, runs=2, reruns=[("quick_tier", False)]),
            "told to stop": dict(times=9, stop=True, passed=False, runs=1, reruns=[]),
        }
        for name, scenario in scenarios.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                worktree, runs = self._worktree_whose_quick_tier_fails(root, scenario["times"])
                stop_event = threading.Event()
                if scenario["stop"]:
                    stop_event.set()
                stage = root / "verify-1"
                got = fixer.run_worktree_verification(worktree, "deadbeef", stage, stop_event=stop_event)
                self.assertEqual(got["pass"], scenario["passed"])
                self.assertEqual(int(runs.read_text(encoding="utf-8")), scenario["runs"])
                self.assertEqual([(r["step"], r["pass"]) for r in got["reruns"]], scenario["reruns"])
                if got["reruns"]:
                    self.assertEqual(got["logs"]["quick_tier-rerun"], str(stage / "quick_tier-rerun.log"))
                    self.assertEqual(got["reruns"][0]["first_returncode"], 1)
                if scenario["passed"]:
                    self.assertEqual(sorted(got["logs"]), ["quick_tier", "quick_tier-rerun", "stage_render", "stage_verify"])
                else:
                    self.assertEqual(got["failed_step"], "quick_tier")
                    self.assertIn("FAIL shiploop-flaky", got["tail"])

    def test_fix_attempts_says_how_a_fix_got_through_and_its_record_keeps_the_reruns(self) -> None:
        self.assertFalse(hasattr(voyage, "_fix_attempts"), "the attempts line lives in report.py now")
        rerun = [{"step": "quick_tier", "first_returncode": 1, "pass": True, "log": "verify-1/quick_tier-rerun.log"}]
        record = fixer._verification_record(1, Path("/stage/verify-1"), {"pass": True, "failed_step": None, "logs": {},
                                                                         "reruns": rerun})
        self.assertEqual(record["reruns"], rerun)
        green = {"attempt": 1, "pass": True, "reruns": []}
        for fix, line in (
            (None, ""),
            ({"verifications": []}, ""),
            ({"verifications": [green]}, "1 verification"),
            ({"verifications": [{**green, "pass": False}, {**green, "attempt": 2}], "sessions": [{"role": "improver"}, {"role": "repair"}]},
             "needed a repair, 2 verifications"),
            ({"verifications": [{**green, "reruns": rerun}]}, "1 verification, quick_tier passed when run again"),
        ):
            with self.subTest(line or "none"):
                self.assertEqual(report.fix_attempts(fix), line)

    def test_the_low_mutation_title_names_the_scoring_rule_and_which_ratio_it_is(self) -> None:
        for name, mutation, words in (
            ("loaded", {"ratio": 0.3, "loaded_ratio": 0.45}, "0.4500 on the files its tests load, rule js-3"),
            ("all files", {"ratio": 0.3, "loaded_ratio": None}, "0.3000 on all files, rule js-3"),
        ):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                result = {"pass": True, "quality": {"observed": True, "mutation": {
                    "observed": True, "operator_id": "js-3", "killed": 3, "sites": 10, **mutation}}}
                built = dossier_mod.build_dossier(Path(tmp), result, {})
                titles = [s["title"] for s in built["signals"] if s["signal_id"] == "SIG-QUALITY-LOW-MUTATION"]
                self.assertEqual(len(titles), 1)
                self.assertIn(words, titles[0])
        self.assertIn("SIG-QUALITY-LOW-MUTATION", dossier_mod.SIGNAL_IDS)
        with self.assertRaisesRegex(ValueError, "SIG-NO-SUCH"):
            dossier_mod._signal("SIG-NO-SUCH", "high", "t", "s")

    def _assert_fix_measurement(self, run_dir: Path, signal_id: str, count: int | None, *,
                                quality: dict | None = None, metrics: dict | None = None) -> None:
        result = {"pass": True, "shiploop": {"status": "done"}, "quality": quality or {}}
        dossier_mod.build_dossier(run_dir, result, metrics or {})
        dossier = json.loads((run_dir / "anomaly-dossier.json").read_text(encoding="utf-8"))
        self.assertEqual(dossier["measured_zero_signals"], [signal_id] if count == 0 else [])
        ledger = run_dir / "learning-records.jsonl"
        record = "LR-20261207-123abc"
        learning_records.append("admitted", record, ledger)
        defect = {"id": "D-A", "case": "battleship", "status": "fixed"}
        finding = {"id": "D-A", "record": record, "symptom": {"signal": signal_id}, "symptom_count": 1}
        attempt = {"fix": {"status": "applied", "commit": "deadbeef"}, "triage": {"non_trivial": [finding]}}
        rung = {"attempts": [attempt]}

        measured = voyage._measure_fix({"open_defects": [defect]}, rung, case="battleship",
                                      cycle_num=2, result=result, dossier=dossier, ledger=ledger)[0]
        outcome, defect_status = {0: ("gone", "verified"), None: ("not reached", "not reached")}.get(
            count, ("came back", "came back"))
        self.assertEqual((measured["after"], measured["result"]), (count, outcome))
        self.assertEqual((defect["status"], defect.get("verified_cycle")),
                         (defect_status, 2 if count == 0 else None))
        settled = learning_records.current(ledger)[record]
        self.assertEqual(settled["status"], "verified" if count == 0 else "admitted")
        self.assertEqual(settled["measured"],
                         {"fix_commit": "deadbeef", "result": outcome, "before": 1, "after": count})
        if count is None:
            self.assertTrue(measured.get("reason"))
            self.assertEqual(report.symptom_pairs(attempt), [f"D-A: 1 -> -, not reached ({measured['reason']})"])
        else:
            self.assertNotIn("reason", measured)
            self.assertEqual(report.symptom_pairs(attempt), [f"D-A: 1 -> {count}, {outcome}"])

    def test_low_mutation_fix_requires_a_measured_after_count(self) -> None:
        scenarios = (
            ("loaded ratio clears threshold", {"observed": True, "loaded_ratio": 0.75, "ratio": 0.4219}, 0),
            ("exact threshold", {"observed": True, "ratio": 0.5}, 0),
            ("loaded ratio still weak", {"observed": True, "loaded_ratio": 0.4, "ratio": 0.75}, 1),
            ("global ratio still weak", {"observed": True, "ratio": 0.4219}, 1),
            ("skipped", {}, None),
            ("fixed port", {"observed": False, "reason": "tests bind a fixed port", "refuse_ports": [3000]}, None),
            ("no comparable mutants", {"observed": True, "ratio": None, "loaded_ratio": None}, None),
            ("boolean", {"observed": True, "ratio": False}, None),
            ("NaN", {"observed": True, "ratio": float("nan")}, None),
            ("infinite", {"observed": True, "ratio": float("inf")}, None),
            ("out of range", {"observed": True, "ratio": -0.1}, None),
            ("invalid loaded ratio", {"observed": True, "loaded_ratio": "0.8", "ratio": 0.75}, None),
        )
        for name, mutation, count in scenarios:
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                self._assert_fix_measurement(Path(tmp), "SIG-QUALITY-LOW-MUTATION", count,
                                             quality={"mutation": mutation})

    def test_trace_crash_fix_requires_a_complete_trace_to_count_zero(self) -> None:
        scenarios = (
            ("no trace aggregate", None, None),
            ("missing count", {"covers": True}, None),
            ("unreadable trace", {"covers": True, "crashed": 0, "error": "unreadable"}, None),
            ("partial trace zero", {"covers": False, "crashed": 0}, None),
            ("unknown coverage", {"crashed": 0}, None),
            ("placeholder", {"covers": True, "crashed": "-"}, None),
            ("boolean", {"covers": True, "crashed": False}, None),
            ("negative", {"covers": True, "crashed": -1}, None),
            ("fraction", {"covers": True, "crashed": 0.5}, None),
            ("complete trace", {"covers": True, "crashed": 0}, 0),
            ("partial trace crash", {"covers": False, "crashed": 2}, 2),
        )
        for name, trace, count in scenarios:
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                metrics = {} if trace is None else {"run_trace": trace}
                self._assert_fix_measurement(Path(tmp), "SIG-TRACE-CRASH", count, metrics=metrics)

    def test_historical_signals_require_a_valid_positive_count_when_measurement_is_required(self) -> None:
        historical = {"schema": "shiploop-sail-dossier/v1", "signals": []}
        for signal_id, evidence in (("SIG-QUALITY-LOW-MUTATION", "mutation"), ("SIG-TRACE-CRASH", "trace")):
            with self.subTest(signal=signal_id):
                symptom = {"signal": signal_id}
                historical_positive = {**historical, "signals": [{"signal_id": signal_id, "count": 1}]}
                self.assertEqual(triage.symptom_count(symptom, historical_positive), (1, None))
                count, reason = triage.symptom_count(symptom, historical)
                self.assertIsNone(count)
                self.assertIn(evidence, reason)
                for fields in ({}, {"count": 0}, {"count": False}, {"count": "unknown"}):
                    bad_signal = {**historical, "signals": [{"signal_id": signal_id, **fields}]}
                    count, reason = triage.symptom_count(symptom, bad_signal)
                    self.assertIsNone(count)
                    self.assertIn("no valid positive count", reason)
        for missing in (None, {}):
            with self.subTest(missing=missing):
                count, reason = triage.symptom_count({"signal": "SIG-TRUNC-SEVERE"}, missing)
                self.assertIsNone(count)
                self.assertIn("dossier", reason)

    def test_the_reviewer_and_the_judge_are_asked_for_the_symptom_as_a_count(self) -> None:
        self.assertIn('"symptom":', review_module.SCHEMA)
        with tempfile.TemporaryDirectory() as tmp:
            prompt = judge.judge_prompt(Path(tmp), _make_v2_review([]), "c1-a1")
        self.assertIn("symptom", prompt)


class SailDefaultsTests(unittest.TestCase):
    """Sail's own defaults (the owner's decisions D3 and D5 of 2026-12-07): delivery only when asked for; the subject
    on Sonnet, the improver on Opus; the reviewer and the judge on the harness's own defaults, which have the read-only
    sandbox the judge needs."""

    SONNET = {"host": "claude", "model": "claude-sonnet-5-5", "effort": "medium"}
    OPUS_XHIGH = {"host": "claude", "model": "claude-opus-5-5", "effort": "xhigh"}

    @staticmethod
    def harness(role: str, **given) -> dict:
        """The profile the harness itself resolves for ``role`` (its environment override included)."""
        return hosts.resolve_role(role, given)

    def test_delivery_is_off_unless_autopilot_is_given(self) -> None:
        self.assertFalse(voyage.parse_args([]).autopilot, "a voyage delivers unless told not to")
        self.assertTrue(voyage.parse_args(["--autopilot"]).autopilot)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            voyage.parse_args(["--worktree-only"])

    def _sail(self, repo: Path, out: Path, seen: dict, *, resume: bool = False, max_cycles_per_rung: int = 100,
              **role_flags) -> int:
        """A one-rung `hello` voyage: c1 draws one material finding, c2 none. `seen` collects the host, model and effort
        each role was given: the subject from run.py's command line, the others from what the engine hands them."""
        helper = MockedVoyageFlowTests()

        def flag(cmd, name):
            return cmd[cmd.index(name) + 1] if name in cmd else None

        def sub(cmd, *, cwd, env, log_path, quiet, active_holder):
            seen.setdefault("subject", []).append({key: flag(cmd, f"--{key}") for key in ("host", "model", "effort")})
            helper._write_fake_run_result(Path(cmd[cmd.index("--output") + 1]), "hello", passed=True)
            return 0

        def review_fn(run_dir, **kwargs):
            seen.setdefault("reviewer", []).append({key: kwargs.get(key) for key in ("host", "model", "effort")})
            return _make_v2_review([helper._material_discovery("D-A")] if run_dir.name.endswith("-c1") else [])

        def judge_fn(_run_dir, rev, **kwargs):
            seen.setdefault("judge", []).append({key: kwargs.get(key) for key in ("host", "model", "effort")})
            return _make_verdict(rev, [{"id": d["id"], "status": "supported", "reason": "ok", "evidence": ["result.json"],
                                        "disposition": "implement"} for d in rev.get("discoveries") or []])

        def fix_fn(worktree, *, args, cycle_num, mode, **_kwargs):
            seen.setdefault("improver", []).append(dict(iterate.role_profile(args, "improver")))
            (worktree / "skills" / "shiploop" / "SKILL.md").write_text(f"# fixed c{cycle_num}\n", encoding="utf-8")
            _git(worktree, "add", "skills/shiploop/SKILL.md")
            _git(worktree, "commit", "-q", "-m", f"fix: c{cycle_num}")
            return {"status": "applied", "mode": mode, "commit": _git(worktree, "rev-parse", "--short", "HEAD")}

        flags = {"host": None, **role_flags}
        with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
            return voyage.run_voyage(
                _sample_args(cases="hello", output=out, resume=resume, max_cycles_per_rung=max_cycles_per_rung, **flags),
                repo_root=repo,
                run_subprocess_fn=sub,
                review_fn=review_fn,
                judge_fn=judge_fn,
                fix_fn=fix_fn,
                hub_start_fn=lambda *a, **k: None,
                hub_ensure_fn=lambda *a, **k: None,
                hub_stop_fn=lambda *a, **k: True,
            )

    def test_a_voyage_runs_sonnet_as_subject_the_harness_reviewer_and_judge_and_opus_as_improver(self) -> None:
        reviewer, judge_role = self.harness("reviewer"), self.harness("judge")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"
            seen: dict = {}
            self.assertEqual(self._sail(repo, out, seen), 0)
            self.assertEqual(seen["subject"], [self.SONNET, self.SONNET], "the subject is not Sonnet at medium")
            self.assertEqual(seen["reviewer"][0], reviewer, "the reviewer is not the harness's reviewer")
            self.assertEqual(seen["judge"][0], judge_role, "the judge is not the harness's judge")
            self.assertIn(judge_role["host"], judge.JUDGE_HOSTS)
            self.assertEqual(seen["improver"], [self.OPUS_XHIGH], "the improver is not Opus at extra high")
            state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state.get("roles"), {"subject": self.SONNET, "reviewer": reviewer, "judge": judge_role,
                                                  "improver": self.OPUS_XHIGH}, "the state does not hold the roles")
            log = (out / "voyage-log.md").read_text(encoding="utf-8")
            self.assertIn("- **Subject:** claude `claude-sonnet-5-5`, effort medium", log)
            for label, profile in (("Reviewer", reviewer), ("Judge", judge_role)):
                self.assertIn(f"- **{label}:** {profile['host']} `{profile['model']}`, effort {profile['effort'] or '-'}",
                              log)
            self.assertIn("- **Improver and repair:** claude `claude-opus-5-5`, effort xhigh", log)
            self.assertIn("improver and repair <code>claude</code> <code>claude-opus-5-5</code> xhigh",
                          (out / "voyage-summary.html").read_text(encoding="utf-8"))
        # The reviewer and judge follow the harness by reference: its Antigravity orchestrator override reaches them, and
        # the alias resolves for any Antigravity role.
        with mock.patch.dict(os.environ, {hosts.ANTIGRAVITY_ORCHESTRATOR_ENV: "gemini-pro-orchestrator-argon"}):
            roles = voyage.sail_roles(_sample_args())
            self.assertEqual({roles[r]["model"] for r in ("reviewer", "judge")}, {"gemini-pro-orchestrator-argon"})
            roles = voyage.sail_roles(_sample_args(improver_host="antigravity", improver_model="orchestrator",
                                                   reviewer_model="orchestrator"))
            self.assertEqual({roles[r]["model"] for r in ("reviewer", "improver")}, {"gemini-pro-orchestrator-argon"})
            neon = {"host": "antigravity", "model": "gemini-pro-orchestrator-neon", "effort": None}
            roles = voyage.sail_roles(_sample_args(reviewer_model="orchestrator"),
                                      {**voyage.SAIL_ROLE_DEFAULTS, "reviewer": neon, "judge": neon})
            self.assertEqual(roles["judge"]["model"], "gemini-pro-orchestrator-neon",
                             "a resumed voyage's recorded judge gave way to the environment")
            self.assertEqual(roles["reviewer"]["model"], "gemini-pro-orchestrator-argon",
                             "the orchestrator alias given at resume was not resolved")
        # Every other E2E driver keeps the harness's defaults.
        self.assertEqual(hosts.ROLE_DEFAULTS["subject"]["host"], hosts.RUN_DEFAULT_HOST)
        self.assertEqual(hosts.RUN_DEFAULT_HOST, "antigravity")

    def test_flags_win_over_sails_defaults(self) -> None:
        sol = {"host": "codex", "model": hosts.CODEX_DEFAULT_MODEL, "effort": "medium"}
        other = "gemini-pro-orchestrator"
        scenarios = {
            # The other driver the owner named: the same command with --host codex at medium.
            "Sol subject": (dict(host="codex", effort="medium"),
                            {"subject": sol, "reviewer": self.harness("reviewer"), "judge": self.harness("judge"),
                             "improver": self.OPUS_XHIGH}),
            # A changed host takes the harness's defaults for that host; an explicit model or effort then wins.
            "per-role flags": (dict(reviewer_host="codex", judge_effort="high", improver_effort="max"),
                               {"subject": self.SONNET,
                                "reviewer": self.harness("reviewer", host="codex"),
                                "judge": self.harness("judge", effort="high"),
                                "improver": {**self.OPUS_XHIGH, "effort": "max"}}),
            # The voyages of 2026-12-02 to 12-06 ran every role on Antigravity: now the judge and the improver take
            # another Antigravity model than the subject's.
            "all-Antigravity reproduction": (
                dict(host="antigravity", judge_model=other, improver_host="antigravity", improver_model=other),
                {"subject": hosts.resolve_role("subject", {"host": "antigravity"}),
                 "reviewer": self.harness("reviewer"),
                 "judge": self.harness("judge", model=other),
                 "improver": self.harness("improver", host="antigravity", model=other)}),
        }
        for name, (flags, roles) in scenarios.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp).resolve()
                repo, _ = _init_temp_repo(tmp_path)
                out = tmp_path / "campaign"
                seen: dict = {}
                self.assertEqual(self._sail(repo, out, seen, **flags), 0)
                subject = {key: roles["subject"][key] for key in ("host", "model")}
                self.assertEqual([{k: v for k, v in s.items() if k != "effort"} for s in seen["subject"]], [subject] * 2)
                self.assertEqual({s["effort"] for s in seen["subject"]}, {roles["subject"]["effort"]})
                self.assertEqual(seen["reviewer"][0], roles["reviewer"])
                self.assertEqual(seen["judge"][0], roles["judge"])
                self.assertEqual(seen["improver"], [roles["improver"]])
                self.assertEqual(json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))["roles"], roles)

    def test_a_judge_or_improver_on_the_subjects_own_model_is_refused_before_anything_starts(self) -> None:
        scenarios = {
            # --host antigravity alone: the judge's default is the Antigravity subject's own host and model.
            "judge on the Antigravity subject's default": (dict(host="antigravity"),
                                                           ["the judge", "subject", "--judge-model"]),
            "judge on the Sol subject's host and model": (dict(host="codex", effort="medium", judge_host="codex"),
                                                          ["the judge", "subject", "--judge-model"]),
            "improver on the Sol subject's host and model": (dict(host="codex", effort="medium", improver_host="codex"),
                                                             ["the improver", "subject", "--improver-model"]),
            # A host judge.py cannot judge on: refused before anything starts, not at the first assessment.
            "judge on a host without the read-only sandbox": (dict(judge_host="claude"),
                                                              ["the judge cannot run on claude", "--judge-host"]),
        }
        for name, (flags, expected) in scenarios.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp).resolve()
                repo, _ = _init_temp_repo(tmp_path)
                out = tmp_path / "campaign"
                seen: dict = {}
                with self.assertRaises(SystemExit) as refused:
                    self._sail(repo, out, seen, **flags)
                message = str(refused.exception)
                for words in expected:
                    self.assertIn(words, message)
                self.assertEqual(seen, {}, "a session started before the refusal")
                self.assertFalse(out.exists(), "the campaign folder was made before the refusal")
                self.assertEqual(len(_git(repo, "worktree", "list").splitlines()), 1, "a worktree was made")

    def test_resume_keeps_the_roles_the_voyage_recorded(self) -> None:
        sol = {"host": "codex", "model": hosts.CODEX_DEFAULT_MODEL, "effort": "medium"}
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"
            seen: dict = {}
            self.assertEqual(self._sail(repo, out, seen, host="codex", effort="medium", max_cycles_per_rung=1), 1)
            # Resumed with no role flag: the voyage stays on the roles it began with, not Sail's defaults.
            self.assertEqual(self._sail(repo, out, seen, resume=True), 0)
            self.assertEqual(seen["subject"], [sol, sol], "the resume moved the half-done voyage to another subject")
            self.assertEqual(json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))["roles"]["subject"], sol)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            repo, _ = _init_temp_repo(tmp_path)
            out = tmp_path / "campaign"
            seen = {}
            self.assertEqual(self._sail(repo, out, seen, host="codex", effort="medium", max_cycles_per_rung=1), 1)
            # A state written before roles were recorded: the resume takes Sail's defaults (and records them).
            state = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
            state.pop("roles", None)
            (out / "voyage-state.json").write_text(json.dumps(state), encoding="utf-8")
            self.assertEqual(self._sail(repo, out, seen, resume=True), 0)
            self.assertEqual(seen["subject"], [sol, self.SONNET])
            self.assertEqual(json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))["roles"]["subject"],
                             self.SONNET)


# A session that sleeps: it writes its pid and the pid of a child in its own process group to argv[1], then sleeps
# argv[3] seconds. With argv[2] == "ignore" it and its child ignore SIGINT and SIGTERM, so only a kill of the group ends it.
SLEEPING_SESSION = """\
import os, signal, subprocess, sys, time
if sys.argv[2] == "ignore":
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
child = subprocess.Popen([sys.executable, "-c", f"import time; time.sleep({sys.argv[3]})"])
with open(sys.argv[1] + ".tmp", "w") as handle:
    handle.write(f"{os.getpid()} {child.pid}")
os.replace(sys.argv[1] + ".tmp", sys.argv[1])
time.sleep(float(sys.argv[3]))
"""


def _gone(pid: int, within: float = 5.0) -> bool:
    deadline = time.monotonic() + within
    while True:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)


def _kill_left(pid: int) -> None:
    """SIGKILL a process this test started, should a stop under test have left it."""
    with contextlib.suppress(ProcessLookupError):
        os.kill(pid, signal.SIGKILL)


@unittest.skipUnless(threading.current_thread() is threading.main_thread(),
                     "run_voyage installs its signal handlers only on the main thread")
class StopOnSignalTests(unittest.TestCase):
    """Ctrl-C stops the session the voyage is waiting on (the owner's decision D6 of 2026-12-07)."""

    KINDS = ("case run", "review session", "judge session", "improver session", "verification step")

    def _signal_once_started(self, pidfile: Path) -> dict:
        """Send SIGINT once the sleeping session has written its pids, as Ctrl-C does: to the voyage's main thread, the
        one thread a voyage has while it waits on a run or a verification step (a model session adds a reader thread)."""
        sent: dict = {}

        def watch() -> None:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline and not pidfile.is_file():
                time.sleep(0.05)
            if pidfile.is_file():
                sent["pids"] = [int(p) for p in pidfile.read_text(encoding="utf-8").split()]
                sent["at"] = time.monotonic()
                signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)

        threading.Thread(target=watch, daemon=True).start()
        return sent

    def _stop_then_resume(self, tmp_path: Path, kind: str) -> dict:
        repo, _ = _init_temp_repo(tmp_path)
        out = tmp_path / "campaign"
        pidfile = tmp_path / "session.pids"
        sleeper = tmp_path / "sleeping_session.py"
        sleeper.write_text(SLEEPING_SESSION, encoding="utf-8")
        # The case run ignores the signal, so its group must be killed after the grace; the others end on it.
        session = [sys.executable, str(sleeper), str(pidfile), "ignore" if kind == "case run" else "die", "30"]
        if kind == "verification step":
            (repo / "test" / "run-all.sh").write_text(f"#!/usr/bin/env bash\nexec {shlex.join(session)}\n", encoding="utf-8")
            _git(repo, "commit", "-q", "-am", "the quick tier sleeps")
        helper = MockedVoyageFlowTests()
        cases = "hello,csv-report" if kind == "case run" else "hello"
        material = kind in ("improver session", "verification step")
        first = {"voyage": True}
        launches: list[str] = []
        calls = {"review": 0, "judge": 0, "improver": 0}

        def session_of(stage: Path) -> dict:
            stage.mkdir(parents=True, exist_ok=True)
            return hosts.run_agent(list(session), tmp_path, dict(os.environ), stage / "events.jsonl",
                                   stage / "stderr.txt", 120)

        def sub(cmd, *, cwd, env, log_path, quiet, active_holder):
            rdir = Path(cmd[cmd.index("--output") + 1])
            launches.append(rdir.name)
            if kind == "case run" and first["voyage"] and rdir.name == "csv-report-c1":
                return voyage._run_streaming_subprocess(session, cwd=cwd, env=env, log_path=log_path, quiet=True,
                                                        active_holder=active_holder)
            helper._write_fake_run_result(rdir, cmd[cmd.index("--case") + 1], passed=True)
            return 0

        def review_fn(run_dir, **_kwargs):
            calls["review"] += 1
            if kind == "review session" and first["voyage"]:
                session_of(tmp_path / "review-session")
                return {"validity": {"status": "invalid", "reasons": ["the session was stopped"]}}
            found = [helper._material_discovery("D-A")] if material and run_dir.name.endswith("-c1") else []
            return _make_v2_review(found)

        def judge_fn(_run_dir, rev, **_kwargs):
            calls["judge"] += 1
            if kind == "judge session" and first["voyage"]:
                session_of(tmp_path / "judge-session")
                return {"validity": {"status": "invalid", "reasons": ["the session was stopped"]}}
            return _make_verdict(rev, [{"id": d["id"], "status": "supported", "reason": "ok",
                                        "evidence": ["result.json"], "disposition": "implement"}
                                       for d in rev.get("discoveries") or []])

        def improver(worktree, _prompt, stage_dir, _case, _profile, **_kw):
            calls["improver"] += 1
            base = _git(worktree, "rev-parse", "HEAD")
            change = {"process": {"status": "exited", "returncode": 0, "elapsed_seconds": 1.0}, "report": {},
                      "base": base, "commits": [], "changed": [], "out_of_scope": [], "uncommitted": [],
                      "withheld": [], "held_out_named": 0, "grading": {"changed": []}}
            if kind == "improver session" and first["voyage"]:
                return {**change, "process": session_of(stage_dir)}
            stage_dir.mkdir(parents=True, exist_ok=True)
            (stage_dir.parent / "fix-plan.md").write_text("# Plan\n", encoding="utf-8")
            (worktree / "changes" / "shiploop").mkdir(parents=True, exist_ok=True)
            (worktree / "changes" / "shiploop" / "fix.md").write_text("---\nbump: patch\n---\nFix.\n", encoding="utf-8")
            skill = worktree / "skills" / "shiploop" / "SKILL.md"
            skill.write_text(skill.read_text(encoding="utf-8") + f"fix {calls['improver']}\n", encoding="utf-8")
            _git(worktree, "add", "skills/shiploop", "changes/shiploop")
            _git(worktree, "commit", "-q", "-m", f"fix {calls['improver']}")
            return {**change, "commits": [_git(worktree, "rev-parse", "HEAD")],
                    "changed": ["skills/shiploop/SKILL.md", "changes/shiploop/fix.md"]}

        def passing_verify(_worktree, _base, stage_dir, **_kw):
            stage_dir.mkdir(parents=True, exist_ok=True)
            return {"pass": True, "failed_step": None, "returncode": 0, "logs": {}, "tail": ""}

        def sail(resume: bool) -> int:
            verify = fixer.run_worktree_verification if (kind == "verification step" and first["voyage"]) else passing_verify
            with mock.patch.object(voyage, "_build_worktree_plugin", return_value=repo / "plugins" / "shiploop"):
                return voyage.run_voyage(
                    _sample_args(cases=cases, output=out, resume=resume),
                    repo_root=repo,
                    run_subprocess_fn=sub,
                    review_fn=review_fn,
                    judge_fn=judge_fn,
                    fix_fn=functools.partial(fixer.apply_fix_cycle, improver_fn=improver, verify_fn=verify),
                    hub_start_fn=lambda *a, **k: None,
                    hub_ensure_fn=lambda *a, **k: None,
                    hub_stop_fn=lambda *a, **k: True,
                )

        sent = self._signal_once_started(pidfile)
        try:
            with mock.patch.object(voyage, "STOP_GRACE_SECONDS", 1.0, create=True):
                rc = sail(resume=False)
            returned = time.monotonic()
            gone = {pid: _gone(pid) for pid in sent.get("pids") or []}
        finally:
            for pid in sent.get("pids") or []:  # a process this test started that a stop missed: still alive, so still ours
                if not _gone(pid, within=0.0):
                    _kill_left(pid)
        stopped = json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))
        before = {"launches": list(launches), "calls": dict(calls)}
        first["voyage"] = False
        resumed_rc = sail(resume=True)
        return {"rc": rc, "seconds": returned - sent["at"] if "at" in sent else None, "stopped": stopped,
                "gone": gone, "before": before, "resumed_rc": resumed_rc, "launches": launches, "calls": calls,
                "state": json.loads((out / "voyage-state.json").read_text(encoding="utf-8"))}

    def test_ctrl_c_stops_the_running_session_and_resume_repeats_no_finished_unit(self) -> None:
        # What ran before the stop, and in all, for each kind; the unit the signal cut short is the one run again.
        expected = {
            "case run": dict(before=["hello-c1", "csv-report-c1"],
                             launches=["hello-c1", "csv-report-c1", "csv-report-c1"],
                             calls={"review": 2, "judge": 2, "improver": 0}),
            "review session": dict(before=["hello-c1"], launches=["hello-c1"],
                                   calls={"review": 2, "judge": 1, "improver": 0}),
            "judge session": dict(before=["hello-c1"], launches=["hello-c1"],
                                  calls={"review": 2, "judge": 2, "improver": 0}),
            "improver session": dict(before=["hello-c1"], launches=["hello-c1", "hello-c2"],
                                     calls={"review": 2, "judge": 2, "improver": 2}),
            "verification step": dict(before=["hello-c1"], launches=["hello-c1", "hello-c2"],
                                      calls={"review": 2, "judge": 2, "improver": 2}),
        }
        for kind in self.KINDS:
            with self.subTest(kind), tempfile.TemporaryDirectory() as tmp:
                got = self._stop_then_resume(Path(tmp).resolve(), kind)
                self.assertIsNotNone(got["seconds"], "the session never started")
                # The case run ignores the signal: its group is killed after the grace (1 s here).
                self.assertLess(got["seconds"], 6.0 if kind == "case run" else 5.0,
                                "the voyage waited for the session to end by itself")
                self.assertTrue(all(got["gone"].values()), f"a process of the stopped session is still there: {got['gone']}")
                self.assertEqual((got["rc"], got["stopped"]["status"]), (1, "HALT_INTERRUPTED"))
                self.assertEqual(got["before"]["launches"], expected[kind]["before"])
                self.assertEqual((got["resumed_rc"], got["state"]["status"]), (0, "PASS"))
                self.assertEqual(got["launches"], expected[kind]["launches"], "a finished run was launched again")
                self.assertEqual(got["calls"], expected[kind]["calls"])
                hello = got["state"]["rungs"][0]
                self.assertEqual(hello["status"], "PASS")
                if kind in ("improver session", "verification step"):
                    self.assertEqual(got["stopped"]["rungs"][0]["attempts"][0]["fix"]["status"], "in_progress")
                    self.assertIn("interrupted_fix", hello["attempts"][0])
                    self.assertEqual([a["cycle"] for a in hello["attempts"]], [1, 2])
                if kind in ("review session", "judge session"):
                    self.assertEqual(got["stopped"]["rungs"][0]["attempts"], [])
                    self.assertEqual(got["stopped"]["rungs"][0]["unassessed_run"]["cycle"], 1)
                    self.assertNotIn("unassessed_run", hello)


if __name__ == "__main__":
    unittest.main()
