#!/usr/bin/env python3
"""Exercise real Git routing and qualification guards, not a second policy copy."""
import contextlib
import io
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import ci_policy as policy

ROOT = Path(__file__).resolve().parents[1]


class CIPolicyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="skill-craft-ci-policy-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test")
        self.write("README.md", "initial\n")
        self.write("code.py", "initial\n")
        self.write(".gitignore", "__pycache__/\nignored/\n")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, stderr=subprocess.PIPE).decode().strip()

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def event(self, base=None, head=None):
        return {"pull_request": {"base": {"sha": base or self.base}, "head": {"sha": head or self.git("rev-parse", "HEAD")}}}

    def test_single_prompt_card_and_its_notes_only(self):
        path = "skills/shape-and-ship/SKILL.md"
        note = "changes/shape-and-ship/example.md"
        card = "---\nname: shape-and-ship\nmetadata:\n  skill_craft:\n    kind: prompt-only\n---\nBody\n"
        self.write(path, card)
        base = self.commit()
        self.assertFalse(policy.card_only(self.root, self.base, [path]))
        self.write(path, card + "Edit\n")
        self.write(note, "Note\n")
        self.commit()
        self.assertTrue(policy.card_only(self.root, base, [path, note]))
        self.assertTrue(policy.card_only(self.root, base, [path]))
        for extra in ("test/example.py", "changes/other/foo.md", "skills/another/SKILL.md",
                      "changes/shape-and-ship/nested/note.md"):
            self.assertFalse(policy.card_only(self.root, base, [path, extra]))
        for kind in ("mixed", "script-backed", "prompt-only\n    kind: mixed"):
            self.assertFalse(policy.prompt_card(card.replace("prompt-only", kind), "shape-and-ship"))
        self.assertTrue(policy.prompt_card(card.replace("metadata:", "metadata:\n  short-description: Test"),
                                           "shape-and-ship"))
        self.assertFalse(policy.prompt_card(card.replace("  skill_craft:", "  other:"), "shape-and-ship"))
        (self.root / path).unlink()
        self.commit()
        self.assertFalse(policy.card_only(self.root, base, [path]))
        (self.root / path).symlink_to("elsewhere")
        self.commit()
        self.assertFalse(policy.card_only(self.root, base, [path]))

    def test_card_selection_includes_direct_readers_even_when_nightly(self):
        core = {"skill-frontmatter", "marketplace-package", "installed-skill-invocation"}
        for leaf, reader in (("shape-and-ship", "marketplace-package"),
                             ("ci-strategy", "prompt-marketplace-contract"),
                             ("compare-prompts", "prompt-marketplace-contract"),
                             ("c-plan", "prompt-marketplace-contract"),
                             ("improve-agent", "ask-agent-current-workspace"),
                             ("sail-shiploop", "shiploop-navigator-contract")):
            path = f"skills/{leaf}/SKILL.md"
            targets = policy.suite_catalog.targeted([path])
            self.assertIn(reader, targets)
            self.assertEqual({s.id for s in policy.suite_catalog.select(["card"], [path])}, core | targets)

    def test_manual_dispatch_requires_a_known_tier(self):
        for tier, chosen in (("quick", "full"), ("release", "release"), ("full", "full")):
            self.assertEqual(policy.select(self.root, "workflow_dispatch", {}, tier)[0], chosen)
        for tier in ("", "smoke"):
            with self.assertRaises(ValueError):
                policy.select(self.root, "workflow_dispatch", {}, tier)

    def test_a_scheduled_run_is_the_full_tier(self):
        tier, reason, base = policy.select(self.root, "schedule", {}, "")
        self.assertEqual((tier, base), ("full", ""))
        self.assertIn("scheduled", reason)

    def test_only_a_release_commit_push_runs_the_release_tier(self):
        self.write("code.py", "changed\n")
        change = self.commit()
        self.assertEqual(policy.select(self.root, "push", {"before": self.base}, ""),
                         ("quick", "pushed changes", self.base))
        self.write("CHANGELOG.md", "release\n")
        self.git("add", ".")
        self.git("commit", "-qm", "release: demo 1.0.0\n\nSkill-Craft-Release: demo@1.0.0")
        self.assertEqual(policy.select(self.root, "push", {"before": change}, "")[0], "release")
        self.assertTrue(policy.is_release(self.root))
        self.assertFalse(policy.is_release(self.root, change))
        # A release pushed under a later ordinary commit still runs the release tier.
        self.write("code.py", "after the release\n")
        after = self.commit()
        self.assertEqual(policy.select(self.root, "push", {"before": change}, "")[0], "release")
        self.assertEqual(policy.select(self.root, "push", {}, "")[0], "full")
        self.write("code.py", "later again\n")
        self.commit()
        self.assertEqual(policy.select(self.root, "push", {"before": after}, "")[0], "quick")
        # A release pushed together with a CI edit keeps the full run.
        self.write("test/ci_policy.py", "edited\n")
        self.commit()
        self.assertEqual(policy.select(self.root, "push", {"before": change}, "")[0], "full")

    def test_push_without_a_known_previous_commit_runs_full(self):
        self.write("code.py", "changed\n")
        self.commit()
        for event in ({}, {"before": "0" * 40}, {"before": "f" * 40}, {"before": "HEAD"}, {"before": 123}):
            self.assertEqual(policy.select(self.root, "push", event, "")[::2], ("full", ""))
        self.assertEqual(policy.select(self.root, "unknown", {}, "")[:1], ("full",))

    def test_pr_diffs_from_the_merge_base_not_unrelated_main_changes(self):
        self.write("code.py", "main moved\n")
        main = self.commit()
        self.git("checkout", "-q", "--detach", self.base)
        self.write("docs/report.md", "explanation\n")
        head = self.commit()
        self.assertEqual(policy.select(self.root, "pull_request", self.event(main, head), ""),
                         ("trivial", "documentation/prose changes only (verified by preflight)", self.base))
        self.write("feature.py", "feature\n")
        head2 = self.commit()
        self.assertEqual(policy.select(self.root, "pull_request", self.event(main, head2), ""),
                         ("quick", "pull request changes", self.base))
        self.assertEqual(policy.select(self.root, "pull_request", {}, "")[::2], ("full", ""))
        self.assertEqual(policy.select(self.root, "pull_request", self.event("HEAD", head), "")[0], "full")

    def test_known_ranges_and_exact_infrastructure_policy(self):
        for path in sorted(policy.INFRASTRUCTURE_PATHS):
            with self.subTest(path=path):
                self.git("reset", "--hard", self.base)
                self.write(path, "infrastructure change")
                self.commit()
                self.assertEqual(policy.select(self.root, "push", {"before": self.base}, "")[0], "full")
                self.assertEqual(policy.select(self.root, "pull_request", self.event(), "")[0], "full")
        for path in (
            "skills/shiploop/scripts/shiploop_protocol.py",
            "skills/shiploop/scripts/shiploop_prompts.py",
            "skills/shiploop/scripts/shiploop_knowledge_home.py",
        ):
            with self.subTest(hub=path):
                self.git("reset", "--hard", self.base)
                self.write(path, "hub change")
                self.commit()
                self.assertEqual(policy.select(self.root, "push", {"before": self.base}, "")[0], "full")
        for path in ("README.md", "docs/PORT.md", "LICENSE"):
            with self.subTest(trivial=path):
                self.git("reset", "--hard", self.base)
                self.write(path, "prose change")
                self.commit()
                self.assertEqual(policy.select(self.root, "push", {"before": self.base}, "")[:3:2],
                                 ("trivial", self.base))
        for path in (
            "test/shiploop_e2e/state.py",
            "skills/improve/SKILL.md",
            "skills/ci-strategy/SKILL.md",
            "docs/experiments/baseline-spread-20261009/README.md",
        ):
            with self.subTest(scoped=path):
                self.git("reset", "--hard", self.base)
                self.write(path, "ordinary runtime or mapped change")
                self.commit()
                self.assertEqual(policy.select(self.root, "push", {"before": self.base}, "")[0], "quick")
                self.assertEqual(policy.select(self.root, "workflow_dispatch", {}, "quick")[0], "quick")

    def test_unrelated_history_never_claims_a_narrow_range(self):
        self.git("checkout", "--orphan", "unrelated")
        self.write("other", "unrelated")
        unrelated = self.commit()
        self.git("checkout", "--detach", self.base)
        self.assertEqual(policy.select(self.root, "push", {"before": unrelated}, "")[0], "full")
        self.assertEqual(policy.select(self.root, "pull_request", self.event(unrelated), "")[0], "full")
        for base in (None, "", "0" * 40, "f" * 40, "invalid", unrelated):
            with self.subTest(base=base), self.assertRaisesRegex(ValueError, "push base"):
                policy.boundary_base(self.root, "push", {"before": base}, self.base)

    def test_boundary_validates_merge_candidate_and_exact_push_range(self):
        self.write("code.py", "main")
        main = self.commit()
        self.git("checkout", "--detach", self.base)
        self.write("feature", "feature")
        head = self.commit()
        self.git("checkout", "--detach", main)
        self.git("merge", "--no-ff", "-m", "merge candidate", head)
        candidate = self.git("rev-parse", "HEAD")
        self.assertEqual(policy.boundary_base(self.root, "pull_request", self.event(main, head), candidate), main)
        self.assertEqual(policy.boundary_base(self.root, "push", {"before": self.base}, candidate), self.base)
        for event, expected in ((self.event(head, main), candidate), (self.event(main, head), head)):
            with self.assertRaises(ValueError):
                policy.boundary_base(self.root, "pull_request", event, expected)
        for name in ("schedule", "workflow_dispatch"):
            self.assertIsNone(policy.boundary_base(self.root, name, {}, candidate))
        # Execute the actual workflow command, with the checker replaced by a recording fixture.
        self.write("scripts/check-release-boundary.py", "import sys; print('CHECKED', sys.argv[1:])")
        event_path = self.root / "event.json"
        event_path.write_text(json.dumps({"before": self.base}))
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        job = workflow.split("\n  plan:\n", 1)[1].split("\n  checks:\n", 1)[0]
        command = job.split('        run: python3 -B test/ci_policy.py boundary', 1)[1].splitlines()[0]
        shell = 'python3 -B ' + str(ROOT / 'test/ci_policy.py') + ' boundary' + command
        env = dict(os.environ, EXPECTED_SHA=candidate, GITHUB_EVENT_NAME="push", GITHUB_EVENT_PATH=str(event_path))
        result = subprocess.run(["bash", "-e", "-c", shell], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.base, result.stdout)
        event_path.write_text('{}')
        result = subprocess.run(["bash", "-e", "-c", shell], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('CHECKED', result.stdout)

    def test_stable_node_guard_and_each_setup_step(self):
        guard = ROOT / "test/ci_node_stable.cjs"
        for version in ("v24.1.0", "26.0.0", "v27.0.0-alpha.1", "v27.0.0-beta.2", "v27.0.0-rc.1", "latest", "v01.2.3"):
            result = subprocess.run(["node", "-e", "require(process.argv[1])(process.argv[2])", str(guard), version],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode == 0, version in {"v24.1.0", "26.0.0"})
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        setups = workflow.split('      - uses: actions/setup-node@v7\n')[1:]
        self.assertEqual(len(setups), 2)
        for setup in setups:
            settings, next_step = setup.split('      - name:', 1)
            self.assertIn("node-version: '*'", settings)
            self.assertIn('check-latest: true', settings)
            self.assertIn('run: node test/ci_node_stable.cjs', next_step.split('      - name:', 1)[0])
        self.assertIn("requireStable(process.version)", guard.read_text())

    def test_guard_accepts_only_clean_source_and_declared_bytecode(self):
        self.write("__pycache__/module.pyc", "bytecode")
        with contextlib.redirect_stdout(io.StringIO()):
            policy.guard(self.root, self.base)
        self.write("ignored/result.json", "{}")
        with self.assertRaises(ValueError):
            policy.guard(self.root, self.base)

    def test_guard_rejects_head_tracked_staged_untracked_and_symlink_drift(self):
        for mode in ("head", "tracked", "staged", "untracked", "symlink"):
            with self.subTest(mode=mode):
                self.git("reset", "--hard", self.base)
                self.git("clean", "-fdx")
                if mode == "head":
                    self.write("code.py", "moved")
                    self.commit()
                elif mode in {"tracked", "staged"}:
                    self.write("code.py", "changed")
                    if mode == "staged":
                        self.git("add", "code.py")
                        self.git("restore", "--source=HEAD", "--worktree", "code.py")
                elif mode == "untracked":
                    self.write("new.txt", "output")
                else:
                    (self.root / "__pycache__").mkdir()
                    (self.root / "__pycache__/link.pyc").symlink_to(self.root / "code.py")
                with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                    with contextlib.redirect_stdout(io.StringIO()):
                        policy.guard(self.root, self.base)

    def test_workflow_uses_recorded_merge_candidate_latest_runtimes_and_evidence(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertIn("fetch-depth: 0", workflow)
        self.assertIn("EXPECTED_SHA: ${{ github.sha }}", workflow)
        self.assertIn("ref: ${{ needs.plan.outputs.source_sha }}", workflow)
        self.assertIn("fromJSON(needs.plan.outputs.groups)", workflow)
        # Check every Python setup, rather than accepting one floating block while another stays pinned.
        setups = workflow.split("      - uses: actions/setup-python@v7\n")[1:]
        self.assertEqual(len(setups), 2)
        for setup in setups:
            settings = setup.split("      - ", 1)[0]
            self.assertEqual(re.findall(r"(?m)^          python-version: (.+)$", settings), ["'3.x'"])
            self.assertEqual(re.findall(r"(?m)^          check-latest: (.+)$", settings), ["true"])
        self.assertIn("node-version: '*'", workflow)
        self.assertEqual(workflow.count("check-latest: true"), 4)
        runners = re.findall(r"(?m)^    runs-on: (.+)$", workflow)
        self.assertEqual(len(runners), 3)  # plan, the check matrix and the daily alert
        self.assertEqual(set(runners), {"ubuntu-latest"})
        self.assertIn("fail-fast: false", workflow)
        self.assertIn('--output "$RUNNER_TEMP/hermetic-$TEST_GROUP"', workflow)
        # Stand-in host markers, so the state-home guard sees keepalive and Until Loop leaks on CI too.
        self.assertIn("CLAUDECODE: '1'", workflow)
        self.assertIn("CLAUDE_CODE_SESSION_ID: ci-stand-in", workflow)
        self.assertIn("retention-days: 14", workflow)
        self.assertIn("if-no-files-found: error", workflow)
        self.assertIn("uses: actions/upload-artifact@v7", workflow)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", workflow)
        # One daily full run: it covers the suites a release skips, and a floating runtime or runner image
        # (python 3.x, node latest, ubuntu-latest) can break CI with no commit. Off the hour.
        self.assertEqual(workflow.count("cron:"), 1)
        self.assertRegex(workflow, r"(?m)^  schedule:\n    - cron: '([1-9]|[1-5][0-9]) \d{1,2} \* \* \*'$")
        self.assertNotIn("secrets.", workflow)
        self.assertNotIn("run-integration", workflow)
        self.assertNotIn("--release-sync", workflow)
        self.assertNotIn("browser-fixtures", workflow)
        self.assertNotIn("grok-chat-full-ui", workflow)

    def test_selected_quick_shards_receive_the_planned_range_and_cannot_be_suppressed(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        checks = workflow.split("\n  checks:\n", 1)[1]
        self.assertIn("needs: plan", checks)
        self.assertIn("needs.plan.outputs.tier == 'quick' && '0' || '1'", checks)
        self.assertIn("name: ${{ needs.plan.outputs.tier }} / ${{ matrix.group }}", checks)
        self.assertIn("fail-fast: false", checks)
        self.assertNotIn("max-parallel", checks)
        self.assertNotIn("continue-on-error", checks)
        self.assertIn("if: ${{ needs.plan.outputs.groups != '[]' }}", checks)
        step = checks.split("      - name: Hermetic group\n", 1)[1].split("      - name:", 1)[0]
        commands = "\n".join(line[10:] for line in step.split("        run: |\n", 1)[1].splitlines())
        self.write("test/run-all.sh", 'printf "%s\\n" "$@" > "$RUNNER_TEMP/args"\n')
        for group in ("quick", "quick-1", "quick-2", "card", "core"):
            for base in (self.base, ""):
                result = subprocess.run(["bash", "-eo", "pipefail", "-c", commands], cwd=self.root,
                                        env=dict(os.environ, TEST_GROUP=group, BASE=base, RUNNER_TEMP=str(self.root)),
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, bool(base) or group == "core")
                if result.returncode == 0:
                    args = (self.root / "args").read_text().splitlines()
                    expected = ["--group", group, "--jobs", "4", "--output", str(self.root / ("hermetic-" + group))]
                    if group != "core":
                        expected += ["--changed-from", base]
                    self.assertEqual(args, expected)

    def test_planner_cli_schedules_broad_quick_and_keeps_original_full_groups(self):
        event, output = self.root / "event.json", self.root / "output"
        summary = self.root / "summary"
        event.write_text(json.dumps({"before": self.base}))
        self.write("test/shiploop_e2e/run.py", "ordinary harness change")
        head = self.commit()
        env = dict(os.environ, GITHUB_EVENT_PATH=str(event), GITHUB_EVENT_NAME="push",
                   GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
        result = subprocess.run(["python3", "-B", str(ROOT / "test/ci_policy.py"), "plan",
                                 "--expected-sha", head], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        planned = json.loads(result.stdout)
        self.assertEqual(planned["groups"], ["fast", "quick-1", "quick-2"])
        self.assertEqual(planned["base"], self.base)
        self.assertEqual(policy.FULL_GROUPS,
                         ["core", "shiploop-1", "shiploop-2", "shiploop-3"])

    def test_checks_job_turns_git_background_maintenance_off_before_it_runs_the_suites(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        job = workflow.split("\n  checks:\n", 1)[1]
        setting = "git config --global maintenance.auto false"
        # A commit makes git start a detached `git maintenance run --auto`, which holds objects/maintenance.lock for a
        # moment; fixtures that inventory or copy a tree right after a commit lost the lock to it on CI four times.
        self.assertEqual(job.count(setting), 1)
        self.assertLess(job.index(setting), job.index("bash test/run-all.sh"))
        # Never as GIT_CONFIG_* variables: run-all.sh strips them from every suite and the workspace guards refuse them.
        code = "\n".join(line for line in workflow.splitlines() if not line.lstrip().startswith("#"))
        self.assertNotIn("GIT_CONFIG", code)

    def test_release_boundary_runs_in_plan_before_checks_with_full_history(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        plan_job = workflow.split("\n  plan:\n", 1)[1].split("\n  checks:\n", 1)[0]
        checks_job = workflow.split("\n  checks:\n", 1)[1]
        self.assertIn("fetch-depth: 0", plan_job)
        self.assertIn('ci_policy.py boundary --expected-sha "$EXPECTED_SHA"', plan_job)
        self.assertIn("EXPECTED_SHA: ${{ github.sha }}", plan_job)
        self.assertIn("node-version: '*'", plan_job)
        self.assertLess(plan_job.index("ci_policy.py boundary"), plan_job.index("ci_policy.py plan"))
        self.assertNotIn("needs:", plan_job)
        self.assertIn("needs: plan", checks_job)
        self.assertNotIn("\n  release-boundary:\n", workflow)
        self.assertNotIn("\n  hermetic:\n", workflow)

    def test_plan_cli_records_actual_checkout_and_rejects_wrong_candidate(self):
        event = self.root / "event.json"
        event.write_text(json.dumps({}))
        output, summary = self.root / "output", self.root / "summary"
        env = dict(os.environ, GITHUB_EVENT_PATH=str(event), GITHUB_EVENT_NAME="push", GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
        command = ["python3", "-B", str(ROOT / "test/ci_policy.py"), "plan", "--expected-sha"]
        result = subprocess.run([*command, self.base], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("tier=full", output.read_text())
        self.assertIn('groups=["fast", "core",', output.read_text())
        self.assertEqual(json.loads(result.stdout)["source_sha"], self.base)
        self.assertEqual(json.loads(result.stdout)["groups"],
                         ["fast", "core", "shiploop-1", "shiploop-2", "shiploop-3"])
        output.unlink()
        result = subprocess.run([*command, "f" * 40], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())

    def test_release_tier_plans_its_own_shards(self):
        self.write("CHANGELOG.md", "release\n")
        self.git("add", ".")
        self.git("commit", "-qm", "release: demo 1.0.0\n\nSkill-Craft-Release: demo@1.0.0")
        head = self.git("rev-parse", "HEAD")
        event, output, summary = self.root / "event.json", self.root / "output", self.root / "summary"
        event.write_text(json.dumps({"before": self.base}))
        env = dict(os.environ, GITHUB_EVENT_PATH=str(event), GITHUB_EVENT_NAME="push",
                   GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
        result = subprocess.run(["python3", "-B", str(ROOT / "test/ci_policy.py"), "plan",
                                 "--expected-sha", head], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        planned = json.loads(result.stdout)
        self.assertEqual((planned["tier"], planned["groups"]), ("release", policy.RELEASE_GROUPS))

        from unittest.mock import patch
        event.write_text(json.dumps({"before": self.base, "ref": "refs/heads/main"}))
        with patch.dict(os.environ, env), patch.object(sys, "argv", ["ci_policy", "plan", "--expected-sha", head]), \
                patch("release_reuse.reusable_release", return_value="https://github.com/example/run") as proof, \
                contextlib.redirect_stdout(io.StringIO()) as stdout:
            previous = Path.cwd()
            try:
                os.chdir(self.root)
                self.assertEqual(policy.main(), 0)
            finally:
                os.chdir(previous)
        proof.assert_called_once_with(head, policy.RELEASE_GROUPS)
        reused = json.loads(stdout.getvalue())
        self.assertEqual((reused["tier"], reused["groups"]), ("reused", []))
        self.assertIn("https://github.com/example/run", summary.read_text())

    def test_a_red_daily_run_keeps_one_issue_open_until_a_green_one(self):
        log, issues = self.root / "gh.jsonl", self.root / "issues.json"
        issues.write_text("[]")
        fake = self.root / "gh"
        fake.write_text(f"""#!{sys.executable} -B
import json, sys
from pathlib import Path
args, issues = sys.argv[1:], Path({str(issues)!r})
with Path({str(log)!r}).open("a") as out:
    out.write(json.dumps(args) + "\\n")
if args[:2] == ["issue", "list"]:
    print(issues.read_text())
if args[:2] == ["issue", "create"]:
    issues.write_text(json.dumps([{{"number": 4, "title": args[args.index("--title") + 1]}}]))
if args[:2] == ["issue", "close"]:
    issues.write_text("[]")
""")
        fake.chmod(0o755)
        run = lambda plan, checks: policy.alert("a" * 40, plan, checks, "https://example.invalid/r/1", str(fake),
                                                "someone")
        self.assertEqual(run("success", "success"), "green")
        self.assertEqual(run("success", "failure"), "opened")
        self.assertEqual(run("failure", "skipped"), "commented")
        self.assertEqual(run("success", "success"), "closed")
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        created = next(c for c in calls if c[:2] == ["issue", "create"])
        self.assertIn("@someone", created[-1])
        calls = [c[:2] for c in calls]
        self.assertEqual([c for c in calls if c != ["issue", "list"]],
                         [["issue", "create"], ["issue", "comment"], ["issue", "close"]])
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        job = workflow[workflow.index("\n  alert:\n"):]
        self.assertIn("if: ${{ always() && github.event_name == 'schedule' }}", job)
        self.assertIn("issues: write", job)
        self.assertEqual(workflow.count("issues: write"), 1)

    def test_plan_cli_emits_empty_groups_for_trivial_docs_changes(self):
        self.write("README.md", "docs update\n")
        head = self.commit()
        event, output, summary = self.root / "event.json", self.root / "output", self.root / "summary"
        event.write_text(json.dumps({"before": self.base}))
        env = dict(os.environ, GITHUB_EVENT_PATH=str(event), GITHUB_EVENT_NAME="push",
                   GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
        result = subprocess.run(["python3", "-B", str(ROOT / "test/ci_policy.py"), "plan",
                                 "--expected-sha", head], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        planned = json.loads(result.stdout)
        self.assertEqual(planned["tier"], "trivial")
        self.assertEqual(planned["groups"], [])
        self.assertIn("tier=trivial", output.read_text())
        self.assertIn("groups=[]", output.read_text())


if __name__ == "__main__":
    unittest.main()
