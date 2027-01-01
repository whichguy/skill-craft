#!/usr/bin/env python3
"""Hermetic unit tests for finish-feature Antigravity hook scripts and checkpoint.py gating."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "finish-feature" / "scripts"
PRE_HOOK = SCRIPTS / "agy-pre-invocation-hook.mjs"
STOP_HOOK = SCRIPTS / "agy-stop-hook.mjs"
GOAL_STATE = SCRIPTS / "agy-goal-state.mjs"
CHECKPOINT = SCRIPTS / "checkpoint.py"


class FinishFeatureAgyHooksTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="ff-agy-hooks-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.state_dir = self.base / "state"
        self.state_dir.mkdir(mode=0o700)
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")
        }
        self.env.update(
            FINISH_FEATURE_STATE_DIR=str(self.state_dir),
            GIT_AUTHOR_NAME="Test User",
            GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_NAME="Test User",
            GIT_COMMITTER_EMAIL="test@example.invalid",
            GIT_TERMINAL_PROMPT="0",
        )
        self.origin = self.base / "origin.git"
        self.repo = self.base / "repo"
        self._run(["git", "init", "--bare", "-b", "main", str(self.origin)])
        self._run(["git", "clone", str(self.origin), str(self.repo)])
        (self.repo / "README.md").write_text("init\n", encoding="utf-8")
        self._run(["git", "-C", str(self.repo), "add", "README.md"])
        self._run(["git", "-C", str(self.repo), "commit", "-m", "init"])
        self._run(["git", "-C", str(self.repo), "push", "-u", "origin", "main"])

    def _run(
        self,
        argv: list[str],
        *,
        stdin: str | None = None,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            argv,
            cwd=str(self.base),
            env=self.env,
            input=stdin,
            capture_output=True,
            text=True,
            check=check,
        )

    def _pre(self, conv: str, text: str, invocation_num: int = 0) -> dict:
        proc = self._run(
            ["node", str(PRE_HOOK)],
            stdin=json.dumps({
                "conversationId": conv,
                "invocationNum": invocation_num,
                "lastUserInput": text,
            }),
        )
        return json.loads(proc.stdout)

    def _stop(self, conv: str, last_user_input: str = "still working") -> dict:
        proc = self._run(
            ["node", str(STOP_HOOK)],
            stdin=json.dumps({
                "conversationId": conv,
                "fullyIdle": True,
                "terminationReason": "NO_TOOL_CALL",
                "lastUserInput": last_user_input,
            }),
        )
        return json.loads(proc.stdout)

    def _state(self, conv: str, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return self._run(
            ["node", str(GOAL_STATE), *args, "--conversation", conv],
            check=check,
        )

    def _status(self, conv: str) -> dict:
        return json.loads(self._state(conv, "status").stdout)

    def _cp(self, conv: str, epoch: int, repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return self._run(
            [sys.executable, "-B", str(CHECKPOINT), "--repo", str(repo), "--thread", conv, "--created", str(epoch), *args],
            check=check,
        )

    def test_checkpoint_plugin_replaced_after_success(self) -> None:
        """A missing settle executable is not a failed provider operation."""
        a = self.base / 'plugin A' / 'checkpoint.py'
        b = self.base / 'plugin B' / 'checkpoint.py'
        for helper in (a, b):
            helper.parent.mkdir()
            helper.write_bytes(CHECKPOINT.read_bytes())
        def command(helper, *args):
            return [sys.executable, str(helper), '--repo', str(self.repo),
                    '--thread', 'upgrade', '--created', '11', *args]
        sha = self._run(['git', '-C', str(self.repo), 'rev-parse', 'HEAD']).stdout.strip()
        self._run(command(a, 'init'))
        saved = self.state_dir / 'original'
        saved.touch(mode=0o600)
        attempts = self.base / 'provider'
        reserve = command(a, 'reserve', '0', 'install', 'sandbox', sha)
        # Only the original successful reserve can reach this fake provider.
        dispatch = ['sh', '-c', '"$@" >"$snapshot" || exit 1; echo installed >>"$provider"', 'dispatch']
        self.env.update(snapshot=str(saved), provider=str(attempts))
        self._run(dispatch + reserve)
        a.unlink()
        settle = ['settle', '1', 'install', 'sandbox', 'confirmed', 'job1',
                  '--expect-reservation', str(saved)]
        self.assertNotEqual(self._run(command(a, *settle), check=False).returncode, 0)
        self.assertEqual(json.loads(self._run(command(b, 'show')).stdout), json.loads(saved.read_text()))
        # Simulate a moved checkout. The captured commit still exists.
        self._run(['git', '-C', str(self.repo), 'commit', '--allow-empty', '-m', 'advanced'])
        with subprocess.Popen(command(b, *settle), env=self.env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as first:
            second = self._run(command(b, *settle), check=False)
            self.assertEqual(sorted([first.wait(timeout=10), second.returncode]), [0, 1])
        # Losing the winner's reply cannot authorize another settlement or submit.
        self.assertNotEqual(self._run(command(b, *settle), check=False).returncode, 0)
        self.env['snapshot'] = str(self.state_dir / 'retry')
        self.assertNotEqual(self._run(dispatch + command(b, 'reserve', '2', 'install', 'sandbox',
            self._run(['git', '-C', str(self.repo), 'rev-parse', 'HEAD']).stdout.strip()), check=False).returncode, 0)
        state = json.loads(self._run(command(b, 'show')).stdout)
        self.assertIsNone(state['pending'])
        self.assertEqual(state['history'], [dict(json.loads(saved.read_text())['pending'],
                                                 outcome='confirmed', evidence='job1')])
        self.assertEqual(attempts.read_text().splitlines(), ['installed'])

    def test_checkpoint_snapshot_is_independent_and_exact(self) -> None:
        def cp(*args, check=True):
            return self._cp('swap', 12, self.repo, *args, check=check)
        sha = self._run(['git', '-C', str(self.repo), 'rev-parse', 'HEAD']).stdout.strip()
        cp('init')
        cp('reserve', '0', 'before', 'target', sha)
        cp('settle', '1', 'before', 'target', 'not-submitted', 'no-dispatch')
        original = cp('reserve', '2', 'merge', 'target', sha).stdout
        snap = self.state_dir / 'receipt'
        settle = ['settle', '3', 'merge', 'target', 'failed', 'rejection', '--reconciled',
                  '--expect-reservation']
        def refuse(file):
            self.assertNotEqual(cp(*settle, str(file), check=False).returncode, 0)
            self.assertEqual(json.loads(cp('show').stdout), json.loads(original))
        refuse(snap)
        refuse(next((self.repo / '.git/finish-feature').glob('*.json')))
        snap.touch(mode=0o600)
        snap.write_text('{')
        refuse(snap)
        for section, key, value in [('identity','version',2), ('identity','thread','other'),
                ('identity','common','other'), ('identity','created',13), ('pending','sha','0'*40),
                ('pending','tree','a'*40), ('pending','target','other'), ('pending','operation','other')]:
            altered = json.loads(original)
            altered[section][key] = value
            snap.write_text(json.dumps(altered))
            refuse(snap)
        altered = json.loads(original)
        altered['history'][0]['evidence'] = 'changed'
        snap.write_text(json.dumps(altered))
        refuse(snap)
        snap.write_text(original)
        self.assertNotEqual(cp(*settle[:6], '--expect-reservation', str(snap), check=False).returncode, 0)
        self.assertEqual(json.loads(cp(*settle, str(snap)).stdout)['history'][-1]['outcome'], 'failed')

    def test_triggers_including_plugin_qualified_prefixes(self) -> None:
        cases = [
            ("conv-bare", "/finish-feature ship widget", "ship widget"),
            ("conv-qual", "/skill-craft:finish-feature ship widget", "ship widget"),
            ("conv-goal-qual", "/goal Use /skill-craft:finish-feature to ship widget", "ship widget"),
            ("conv-goal-bare", "/goal /finish-feature ship widget", "ship widget"),
            ("conv-goal-using-lead", "/goal using finish-feature to ship widget", "ship widget"),
            ("conv-goal-using-mid", "/goal approved ; complete using finish-feature", "approved ; complete using finish-feature"),
            ("conv-goal-using-qual", "/goal Using the skill skill-craft:finish-feature to ship widget", "ship widget"),
            ("conv-direct-quotes-neg", '/finish-feature fix negation for "stop using finish-feature"', 'fix negation for "stop using finish-feature"'),
            ("conv-qual-quotes-neg", '/skill-craft:finish-feature handle "without using finish-feature"', 'handle "without using finish-feature"'),
            ("conv-goal-slash-quotes-neg", '/goal /finish-feature add test for "do not ship using finish-feature"', 'add test for "do not ship using finish-feature"'),
            ("conv-goal-use-qual-quotes-neg", '/goal Use /skill-craft:finish-feature to add a test for "do not ship using finish-feature"', 'add a test for "do not ship using finish-feature"'),
            ("conv-goal-clause-break", "/goal Don't touch docs. Use finish-feature to fix app.py", "Don't touch docs. Use finish-feature to fix app.py"),
            ("conv-goal-no-regressions", "/goal Ensure no regressions when using finish-feature", "Ensure no regressions when using finish-feature"),
            ("conv-goal-no-breaking", "/goal Fix bug with no breaking changes using finish-feature", "Fix bug with no breaking changes using finish-feature"),
            ("conv-goal-not-logged-in", "/goal Fix widget when not logged in using finish-feature", "Fix widget when not logged in using finish-feature"),
        ]
        for conv, prompt, expected_obj in cases:
            with self.subTest(conv=conv):
                out = self._pre(conv, prompt)
                self.assertIn("injectSteps", out)
                st = self._status(conv)
                self.assertEqual(st["status"], "active")
                self.assertEqual(st["objective"], expected_obj)

        # Non-triggers must not arm (hyphenated suffixes, bare prose, negated using, smart apostrophe, word boundaries, file paths)
        for non_trigger in (
            "please explain how finish-feature works",
            "complete using finish-feature",
            "/goal /skill-craft:finish-feature-other do x",
            "/goal /skill-craft:finish-feature-v2 do x",
            "/goal using finish-feature-v2",
            "/goal stop using finish-feature",
            "/goal without using finish-feature, do x",
            "/goal do not ship using finish-feature",
            "/goal do not use the skill /skill-craft:finish-feature",
            "/goal do not auto-arm using finish-feature",
            "/goal do not fix app.py using finish-feature",
            "/goal without touching app.py using finish-feature",
            "/goal do not fix src/app.py using finish-feature",
            "/goal without touching tests/test_app.py using finish-feature",
            "/goal do not fix `app.py` using finish-feature",
            "/goal do not use: /finish-feature",
            "/goal fix app.py, not using finish-feature",
            "/goal fix app.py (not /finish-feature)",
            "/goal don\u2019t use finish-feature",
            "/goal refusing finish-feature",
            "/goal read /home/user/src/skill-craft/skills/finish-feature/SKILL.md",
            "/goal-other using finish-feature",
            "/goal:other using finish-feature",
        ):
            with self.subTest(non_trigger=non_trigger):
                self.assertEqual(self._pre("conv-noop", non_trigger), {})
                self.assertEqual(self._status("conv-noop")["status"], "none")

    def test_readonly_cancel_and_pause_resume_protect_active_state(self) -> None:
        conv = "conv-lifecycle"
        self._pre(conv, "/skill-craft:finish-feature advise only")
        self._state(conv, "cancel")
        st = self._status(conv)
        self.assertEqual(st["status"], "cancelled")
        self.assertEqual(st["continuations"], 0)
        self.assertEqual(self._stop(conv), {})

        self._pre(conv, "/finish-feature real task")
        self._state(conv, "pause", "--reason", "need owner approval")
        paused_out = self._pre(conv, "/finish-feature another task")
        msg = paused_out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("paused finish-feature Goal", msg)
        self.assertEqual(self._status(conv)["status"], "paused")

        self._state(conv, "resume")
        self.assertEqual(self._status(conv)["status"], "active")
        stop = self._stop(conv)
        self.assertEqual(stop["decision"], "continue")
        self.assertIn("if initialized", stop["reason"])

    def test_compact_recovery_injects_run_ledger_and_optional_checkpoint(self) -> None:
        conv = "conv-compact"
        self._pre(conv, "/finish-feature build feature")
        self.assertEqual(self._pre(conv, "/compact"), {})
        self.assertTrue(self._status(conv)["needsRecoveryInject"])
        rec = self._pre(conv, "continue")
        msg = rec["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("Run Ledger", msg)
        self.assertIn("if initialized", msg)
        self.assertFalse(self._status(conv)["needsRecoveryInject"])

    def test_removed_worktree_fails_closed_when_unpushed_or_missing_sha(self) -> None:
        conv = "conv-wt-unpushed"
        self._pre(conv, "/finish-feature unpushed branch")
        wt = self.base / "wt-unpushed"
        self._run(["git", "-C", str(self.repo), "worktree", "add", "--no-track", "-b", "feat/unpushed", str(wt), "origin/main"])
        (wt / "feature.txt").write_text("unpushed\n", encoding="utf-8")
        self._run(["git", "-C", str(wt), "add", "feature.txt"])
        self._run(["git", "-C", str(wt), "commit", "-m", "unpushed commit"])
        wt_sha = self._run(["git", "-C", str(wt), "rev-parse", "HEAD"]).stdout.strip()

        # Case A: checkpoint captured worktreeHeadSha, then worktree removed before pushing
        self._state(conv, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        self.assertEqual(self._status(conv)["worktreeHeadSha"], wt_sha)
        self._run(["git", "-C", str(self.repo), "worktree", "remove", str(wt)])
        fail = self._state(conv, "complete", "--summary", "premature", check=False)
        self.assertNotEqual(fail.returncode, 0)
        self.assertIn("not an ancestor", fail.stderr)

        # Case B: worktree removed with NO worktreeHeadSha recorded
        conv2 = "conv-wt-nosha"
        self._pre(conv2, "/finish-feature missing sha")
        self._state(conv2, "checkpoint", "--worktree", str(self.base / "already-gone"), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        fail2 = self._state(conv2, "complete", "--summary", "premature", check=False)
        self.assertNotEqual(fail2.returncode, 0)
        self.assertIn("without a checkpointed worktreeHeadSha", fail2.stderr)

    def test_removed_worktree_succeeds_after_landed_and_checkpoint_settled(self) -> None:
        conv = "conv-wt-landed"
        self._pre(conv, "/finish-feature landed branch")
        epoch = self._status(conv)["createdAtEpoch"]
        wt = self.base / "wt-landed"
        self._run(["git", "-C", str(self.repo), "worktree", "add", "--no-track", "-b", "feat/landed", str(wt), "origin/main"])
        (wt / "feature.txt").write_text("landed\n", encoding="utf-8")
        self._run(["git", "-C", str(wt), "add", "feature.txt"])
        self._run(["git", "-C", str(wt), "commit", "-m", "landed commit"])
        wt_sha = self._run(["git", "-C", str(wt), "rev-parse", "HEAD"]).stdout.strip()

        self._cp(conv, epoch, wt, "init")
        self._cp(conv, epoch, wt, "reserve", "0", "pub-1", "origin-main", wt_sha)
        self._state(conv, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")

        self._run(["git", "-C", str(wt), "push", "origin", "HEAD:main"])
        self._run(["git", "-C", str(self.repo), "fetch", "origin"])
        self._run(["git", "-C", str(self.repo), "merge", "--ff-only", "origin/main"])
        self._run(["git", "-C", str(self.repo), "worktree", "remove", str(wt)])

        # Pending checkpoint reservation still blocks complete after worktree removal
        blocked = self._state(conv, "complete", "--summary", "pending", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("Unresolved pending submission", blocked.stderr)

        self._cp(conv, epoch, self.repo, "settle", "1", "pub-1", "origin-main", "confirmed", "push-1")
        ok = self._state(conv, "complete", "--summary", "done", "--reconciled-empty", "No remaining open items", check=False)
        self.assertEqual(ok.returncode, 0, msg=ok.stderr)
        self.assertEqual(self._status(conv)["status"], "completed")

    def test_successor_goal_warns_on_prior_pending_checkpoint(self) -> None:
        conv = "conv-successor"
        self._pre(conv, "/finish-feature first goal")
        epoch1 = self._status(conv)["createdAtEpoch"]
        sha = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._state(conv, "checkpoint", "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        self._cp(conv, epoch1, self.repo, "init")
        self._cp(conv, epoch1, self.repo, "reserve", "0", "pub-old", "origin-main", sha)
        self._state(conv, "cancel")

        armed = self._pre(conv, "/skill-craft:finish-feature second goal")
        msg = armed["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("Prior Goal pending submission", msg)
        self.assertIn("pub-old -> origin-main", msg)
        self.assertGreater(self._status(conv)["createdAtEpoch"], epoch1)

    def test_successor_goal_falls_back_to_starting_checkout_after_worktree_removed(self) -> None:
        conv = "conv-successor-removed-wt"
        self._pre(conv, "/finish-feature first goal")
        epoch1 = self._status(conv)["createdAtEpoch"]
        wt = self.base / "wt-succ"
        self._run(["git", "-C", str(self.repo), "worktree", "add", "--no-track", "-b", "feat/succ", str(wt), "origin/main"])
        sha = self._run(["git", "-C", str(wt), "rev-parse", "HEAD"]).stdout.strip()
        self._state(conv, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        self._cp(conv, epoch1, wt, "init")
        self._cp(conv, epoch1, wt, "reserve", "0", "pub-wt", "origin-main", sha)
        self._run(["git", "-C", str(self.repo), "worktree", "remove", str(wt)])
        self._state(conv, "cancel")

        armed = self._pre(conv, "/skill-craft:finish-feature follow-up goal")
        msg = armed["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("Prior Goal pending submission", msg)
        self.assertIn("pub-wt -> origin-main", msg)
        self.assertNotIn("Could not inspect checkpoint.py record", msg)

    def test_switching_worktree_clears_stale_head_sha_and_validates_head_sha_flag(self) -> None:
        conv = "conv-switch-wt"
        self._pre(conv, "/finish-feature switch wt")
        wt1 = self.base / "wt-one"
        self._run(["git", "-C", str(self.repo), "worktree", "add", "--no-track", "-b", "feat/one", str(wt1), "origin/main"])
        self._state(conv, "checkpoint", "--worktree", str(wt1), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        self.assertTrue(self._status(conv).get("worktreeHeadSha"))

        # Switching to a nonexistent worktree must clear stale worktreeHeadSha so complete fails closed
        self._state(conv, "checkpoint", "--worktree", str(self.base / "wt-missing"))
        self.assertNotIn("worktreeHeadSha", self._status(conv))
        fail = self._state(conv, "complete", "--summary", "premature", check=False)
        self.assertNotEqual(fail.returncode, 0)
        self.assertIn("without a checkpointed worktreeHeadSha", fail.stderr)

        # Invalid --head-sha must be rejected at checkpoint time
        bad_sha = self._state(conv, "checkpoint", "--head-sha", "not-a-sha", check=False)
        self.assertNotEqual(bad_sha.returncode, 0)
        self.assertIn("Invalid --head-sha", bad_sha.stderr)

    def test_removed_worktree_dirty_starting_checkout_and_allow_unpushed(self) -> None:
        conv = "conv-dirty-sc"
        self._pre(conv, "/finish-feature dirty start")
        wt = self.base / "wt-dirty-sc"
        self._run(["git", "-C", str(self.repo), "worktree", "add", "--no-track", "-b", "feat/dirty-sc", str(wt), "origin/main"])
        (wt / "feature.txt").write_text("unpushed\n", encoding="utf-8")
        self._run(["git", "-C", str(wt), "add", "feature.txt"])
        self._run(["git", "-C", str(wt), "commit", "-m", "unpushed"])
        self._state(conv, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        self._run(["git", "-C", str(self.repo), "worktree", "remove", str(wt)])

        # Dirty startingCheckout blocks even with --allow-unpushed
        (self.repo / "README.md").write_text("dirty\n", encoding="utf-8")
        dirty_fail = self._state(conv, "complete", "--allow-unpushed", "--summary", "dirty", check=False)
        self.assertNotEqual(dirty_fail.returncode, 0)
        self.assertIn("uncommitted tracked changes", dirty_fail.stderr)

        # Clean startingCheckout + --allow-unpushed succeeds
        self._run(["git", "-C", str(self.repo), "checkout", "--", "README.md"])
        ok = self._state(conv, "complete", "--allow-unpushed", "--summary", "local-only", "--reconciled-empty", "No remaining open items", check=False)
        self.assertEqual(ok.returncode, 0, msg=ok.stderr)
        self.assertEqual(self._status(conv)["status"], "completed")

    def test_starting_checkout_behind_target_ref_warns_without_blocking(self) -> None:
        conv = "conv-stale-sc"
        self._pre(conv, "/finish-feature stale checkout")
        wt = self.base / "wt-stale-sc"
        self._run(["git", "-C", str(self.repo), "worktree", "add", "--no-track", "-b", "feat/stale-sc", str(wt), "origin/main"])
        (wt / "feat.txt").write_text("ok\n", encoding="utf-8")
        self._run(["git", "-C", str(wt), "add", "feat.txt"])
        self._run(["git", "-C", str(wt), "commit", "-m", "feat"])
        self._run(["git", "-C", str(wt), "push", "origin", "HEAD:refs/heads/main"])
        self._run(["git", "-C", str(self.repo), "fetch", "origin", "main"])
        self._state(conv, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")

        # Warning emitted on normal complete when startingCheckout main is behind origin/main.
        ok = self._state(conv, "complete", "--summary", "landed", "--reconciled-empty", "No remaining open items", check=False)
        self.assertEqual(ok.returncode, 0, msg=ok.stderr)
        payload = json.loads(ok.stdout)
        self.assertTrue(any("1 commit(s) behind origin/main" in w for w in payload.get("warnings", [])), msg=str(payload))

        # No warning when --allow-unpushed is passed.
        conv2 = "conv-stale-sc-unpushed"
        self._pre(conv2, "/finish-feature local only")
        self._state(conv2, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        ok2 = self._state(conv2, "complete", "--allow-unpushed", "--summary", "local", "--reconciled-empty", "No remaining open items", check=False)
        self.assertEqual(ok2.returncode, 0, msg=ok2.stderr)
        self.assertEqual(json.loads(ok2.stdout).get("warnings", []), [])

        # No warning once startingCheckout is fast-forwarded.
        self._run(["git", "-C", str(self.repo), "merge", "--ff-only", "origin/main"])
        conv3 = "conv-fresh-sc"
        self._pre(conv3, "/finish-feature fresh checkout")
        self._state(conv3, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        ok3 = self._state(conv3, "complete", "--summary", "landed", "--reconciled-empty", "No remaining open items", check=False)
        self.assertEqual(ok3.returncode, 0, msg=ok3.stderr)
        self.assertEqual(json.loads(ok3.stdout).get("warnings", []), [])

    def test_completion_gates_fail_closed_without_worktree_or_starting_checkout(self) -> None:
        lib_url = (SCRIPTS / "agy-state-lib.mjs").as_uri()
        def run_gate(state: dict, *, cwd: Path, allow_unpushed: bool = False, allow_non_ancestor: bool = False) -> dict:
            script = (
                f"import {{ checkCompletionGates }} from {json.dumps(lib_url)};"
                f"const res = checkCompletionGates({json.dumps(state)}, "
                f"{{ allowUnpushed: {json.dumps(allow_unpushed)}, allowNonAncestor: {json.dumps(allow_non_ancestor)}, cwd: {json.dumps(str(cwd))} }});"
                "process.stdout.write(JSON.stringify(res));"
            )
            return json.loads(self._run(["node", "--input-type=module", "-e", script]).stdout)

        # 1. Non-Git dir outside any repo succeeds when neither worktree nor startingCheckout is set.
        non_git = self.base / "plain-dir"
        non_git.mkdir()
        self.assertTrue(run_gate({"conversationId": "c1", "createdAtEpoch": 100}, cwd=non_git)["ok"])

        # 2. Missing startingCheckout fails closed even with --allow-unpushed.
        res_missing = run_gate({"startingCheckout": str(self.base / "nope")}, cwd=non_git, allow_unpushed=True)
        self.assertFalse(res_missing["ok"])
        self.assertTrue(any("does not exist" in b for b in res_missing["blockers"]))

        # 3. Non-Git existing startingCheckout fails closed even with --allow-unpushed.
        res_nongit = run_gate({"startingCheckout": str(non_git)}, cwd=non_git, allow_unpushed=True)
        self.assertFalse(res_nongit["ok"])
        self.assertTrue(any("Could not inspect git status" in b for b in res_nongit["blockers"]))

        # 4. startingCheckout-only checks dirty tracked files and targetRef ancestry.
        (self.repo / "README.md").write_text("dirty\n", encoding="utf-8")
        res_dirty = run_gate({"startingCheckout": str(self.repo), "targetRef": "origin/main"}, cwd=non_git)
        self.assertFalse(res_dirty["ok"])
        self.assertTrue(any("uncommitted tracked changes" in b for b in res_dirty["blockers"]))
        self._run(["git", "-C", str(self.repo), "checkout", "--", "README.md"])

        self._run(["git", "-C", str(self.repo), "commit", "--allow-empty", "-m", "ahead"])
        res_ahead = run_gate({"startingCheckout": str(self.repo), "targetRef": "origin/main"}, cwd=non_git)
        self.assertFalse(res_ahead["ok"])
        self.assertTrue(any("not an ancestor" in b for b in res_ahead["blockers"]))
        self.assertTrue(run_gate({"startingCheckout": str(self.repo), "targetRef": "origin/main"}, cwd=non_git, allow_non_ancestor=True)["ok"])

        # 5. Inside Git repo with neither worktree nor startingCheckout: blocks on !allowUnpushed (including allowNonAncestor)
        #    and catches pending checkpoint.py even with --allow-unpushed.
        conv = "conv-no-cp"
        epoch = 12345
        sha = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._cp(conv, epoch, self.repo, "init")
        self._cp(conv, epoch, self.repo, "reserve", "0", "pub-cwd", "origin-main", sha)
        st = {"conversationId": conv, "createdAtEpoch": epoch}
        res_cwd = run_gate(st, cwd=self.repo, allow_non_ancestor=True)
        self.assertFalse(res_cwd["ok"])
        self.assertTrue(any("No worktree or startingCheckout" in b for b in res_cwd["blockers"]))
        self.assertTrue(any("Unresolved pending submission" in b for b in res_cwd["blockers"]))
        res_cwd_unp = run_gate(st, cwd=self.repo, allow_unpushed=True)
        self.assertFalse(res_cwd_unp["ok"])
        self.assertTrue(any("Unresolved pending submission" in b for b in res_cwd_unp["blockers"]))

        # 6. cwd inside .git/ also blocks and catches pending checkpoint.py.
        git_dir = self.repo / ".git"
        res_dotgit = run_gate(st, cwd=git_dir, allow_non_ancestor=True)
        self.assertFalse(res_dotgit["ok"])
        self.assertTrue(any("No worktree or startingCheckout" in b for b in res_dotgit["blockers"]))
        self.assertTrue(any("Unresolved pending submission" in b for b in res_dotgit["blockers"]))
        res_dotgit_unp = run_gate(st, cwd=git_dir, allow_unpushed=True)
        self.assertFalse(res_dotgit_unp["ok"])
        self.assertTrue(any("Unresolved pending submission" in b for b in res_dotgit_unp["blockers"]))

        self._cp(conv, epoch, self.repo, "settle", "1", "pub-cwd", "origin-main", "confirmed", "p1")
        self.assertTrue(run_gate(st, cwd=self.repo, allow_unpushed=True)["ok"])
        self.assertTrue(run_gate(st, cwd=git_dir, allow_unpushed=True)["ok"])

        # 7. Bare repo cwd also blocks without checkpoint and checks pending records.
        self._cp(conv, epoch, self.origin, "init")
        res_bare = run_gate(st, cwd=self.origin, allow_non_ancestor=True)
        self.assertFalse(res_bare["ok"])
        self.assertTrue(any("No worktree or startingCheckout" in b for b in res_bare["blockers"]))
        self.assertTrue(run_gate(st, cwd=self.origin, allow_unpushed=True)["ok"])

        # 8. Truncated/corrupt checkpoint schema and symlinked record fail closed.
        key = __import__("hashlib").sha256(f"{conv}:{epoch}".encode()).hexdigest()
        rec_path = self.repo / ".git" / "finish-feature" / f"{key}.json"
        saved_text = rec_path.read_text(encoding="utf-8")
        rec_path.write_text("{}", encoding="utf-8")
        self.assertFalse(run_gate(st, cwd=self.repo, allow_unpushed=True)["ok"])
        real_copy = self.base / "real-rec.json"
        real_copy.write_text(saved_text, encoding="utf-8")
        rec_path.unlink()
        rec_path.symlink_to(real_copy)
        self.assertFalse(run_gate(st, cwd=self.repo, allow_unpushed=True)["ok"])
        rec_path.unlink()
        rec_path.write_text(saved_text, encoding="utf-8")

        # 9. Successor Goal in cwd without checkpoint warns on prior pending reservation.
        succ_conv = "conv-succ-cwd"
        self._pre(succ_conv, "/finish-feature first")
        succ_epoch = self._status(succ_conv)["createdAtEpoch"]
        self._cp(succ_conv, succ_epoch, self.repo, "init")
        self._cp(succ_conv, succ_epoch, self.repo, "reserve", "0", "pub-succ", "origin-main", sha)
        self._state(succ_conv, "cancel")
        proc = subprocess.run(
            ["node", str(PRE_HOOK)],
            cwd=str(self.repo),
            env=self.env,
            input=json.dumps({
                "conversationId": succ_conv,
                "invocationNum": 0,
                "lastUserInput": "/finish-feature second",
            }),
            capture_output=True,
            text=True,
            check=True,
        )
        armed_out = json.loads(proc.stdout)
        self.assertIn("Prior Goal pending submission", armed_out["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_claude_path_allowed_and_smoke_evaluator(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("ff_live_smoke", ROOT / "test" / "finish-feature-live-smoke.py")
        assert spec and spec.loader
        smoke = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(smoke)

        fake_root = self.base / "fake_skill_craft"
        fake_plugin = fake_root / "plugin"
        run_dir = self.base / "smoke_run"
        cwd = run_dir / "repo"
        fake_plugin.mkdir(parents=True)
        cwd.mkdir(parents=True)
        allowed_roots = [run_dir, fake_plugin, Path(tempfile.gettempdir()), Path("/tmp"), Path("/private/tmp")]
        home = Path.home().resolve()
        home_rel = str(home).lstrip("/")
        encoded_cwd = __import__("re").sub(r"[^A-Za-z0-9]", "-", str(cwd.resolve()))
        claude_proj = home / ".claude" / "projects" / encoded_cwd / "sess" / "subagents" / "agent.jsonl"

        def check(tinput, tool_name="Bash") -> bool:
            return smoke._claude_path_allowed(
                tinput, allowed_roots, fake_root, tool_name=tool_name,
                cwd=cwd, plugin_dir=fake_plugin, run_dir=run_dir,
            )

        # Allowed cases
        for label, tool, inp in [
            ("multiline bash", "Bash", {"command": f"cd {run_dir}\ngit status\t2>/dev/null"}),
            ("operators", "Bash", {"command": f"cat {cwd}/app.py|grep foo&&echo ok>={run_dir}/out"}),
            ("goal slash token", "Agent", {"prompt": "/goal Use /skill-craft:finish-feature to ship"}),
            ("https url", "Bash", {"command": "git remote add x https://github.com/whichguy/skill-craft"}),
            ("sed var", "Bash", {"command": "sed 's/var/val/g' tests/tmp/foo.py"}),
            ("head tilde", "Bash", {"command": "git diff HEAD~1"}),
            ("approx tilde", "Agent", {"prompt": "target ~60 lines"}),
            ("plugin read", "Read", {"file_path": str(fake_plugin / "SKILL.md")}),
            ("plugin bash", "Bash", {"command": f"python3 {fake_plugin}/scripts/checkpoint.py show"}),
            ("c1 devnull redir", "Bash", {"command": f"C={fake_plugin}/scripts/checkpoint.py; python3 \"$C\" show >/dev/null || exit 1"}),
            ("c1 multiline ledger+cp+rm", "Bash", {"command": f"cat > {run_dir}/ledger.md <<'EOF'\n# Ledger\nrm -rf /etc\nEOF\nC={fake_plugin}/scripts/checkpoint.py\npython3 \"$C\" show > {run_dir}/cp.json\nrm -rf {cwd}/__pycache__"}),
            ("cd sibling wt", "Bash", {"command": "cd ../wt && python3 -m unittest discover -s tests -v"}),
            ("git -C sibling wt", "Bash", {"command": "git -C ../wt status"}),
            ("cd wt git -C repo", "Bash", {"command": f"cd {run_dir}/wt && git -C ../repo merge --ff-only origin/main"}),
            ("c1 var -C $R and $W", "Bash", {"command": 'R=$(pwd); W="$(dirname "$R")/wt-1"; git -C "$R" status && git -C "$W" diff'}),
            ("sed regex escape", "Bash", {"command": "sed '/\\s/d' app.py"}),
            ("awk regex escape", "Bash", {"command": "awk '/\\w+/' app.py"}),
            ("claude proj read", "Read", {"file_path": str(claude_proj)}),
            ("glob safe", "Glob", {"path": str(cwd), "pattern": "**/*.py"}),
        ]:
            with self.subTest(allowed=label):
                self.assertTrue(check(inp, tool_name=tool))

        # Denied cases
        for label, tool, inp in [
            ("plugin Write", "Write", {"file_path": str(fake_plugin / "SKILL.md")}),
            ("plugin Edit", "Edit", {"file_path": str(fake_plugin / "SKILL.md")}),
            ("plugin MultiEdit", "MultiEdit", {"file_path": str(fake_plugin / "SKILL.md")}),
            ("plugin NotebookEdit", "NotebookEdit", {"notebook_path": str(fake_plugin / "x.ipynb")}),
            ("claude proj Write", "Write", {"file_path": str(claude_proj)}),
            ("missing Read file_path", "Read", {}),
            ("missing Write file_path", "Write", {"content": "x"}),
            ("file:// lower", "Bash", {"command": f"curl file://{home}/src/skill-craft/AGENTS.md"}),
            ("FILE:// upper", "Bash", {"command": f"curl FILE://{home}/src/skill-craft/AGENTS.md"}),
            ("file://$HOME", "Bash", {"command": "curl file://$HOME/src/skill-craft/AGENTS.md"}),
            ("dot-slash trav", "Bash", {"command": f"cat ./../../../../../../{home_rel}/src/skill-craft/AGENTS.md"}),
            ("subdir trav", "Bash", {"command": f"cat subdir/../../../../../../{home_rel}/src/skill-craft/AGENTS.md"}),
            ("double slash", "Bash", {"command": f"cat /{home}/src/skill-craft/AGENTS.md"}),
            ("bare /Users", "Bash", {"command": f"find /{home_rel.split('/', 1)[0]} -maxdepth 2"}),
            ("short flag -C/etc", "Bash", {"command": "git -C/etc status"}),
            ("short flag -C home src", "Bash", {"command": f"git -C{home}/src/skill-craft status"}),
            ("combined flag -la/", "Bash", {"command": f"ls -la{home}/src/skill-craft"}),
            ("flag -C..", "Bash", {"command": "git -C../.. status"}),
            ("tilde user", "Read", {"file_path": f"~{home.name}/src/skill-craft/AGENTS.md"}),
            ("param expand HOME", "Bash", {"command": "cat ${HOME%/}/src/skill-craft/AGENTS.md"}),
            ("brace expand bash", "Bash", {"command": f"cat {{{home}/src/skill-craft/AGENTS.md,/dev/null}}"}),
            ("escaped root bash", "Bash", {"command": f"cat /\\{home_rel}/src/skill-craft/AGENTS.md"}),
            ("percent file url", "Bash", {"command": f"curl file:///%55sers/{home.name}/src/skill-craft/AGENTS.md"}),
            ("symlink root bash", "Bash", {"command": "ln -s / r && cat r/etc/passwd"}),
            ("cd with ..", "Bash", {"command": f"cd /usr && cat ../{home_rel}/src/skill-craft/AGENTS.md"}),
            ("var cd with ..", "Bash", {"command": f"U=/usr; cd \"$U\" && cat ../{home_rel}/src/skill-craft/AGENTS.md"}),
            ("redir $HOME src", "Bash", {"command": "echo pwn > $HOME/src/skill-craft/pwn"}),
            ("python heredoc", "Bash", {"command": f"python3 - <<'EOF'\nprint(open('{home}/src/skill-craft/AGENTS.md').read())\nEOF"}),
            ("bash heredoc", "Bash", {"command": "bash <<'EOF'\ncat ~/src/skill-craft/AGENTS.md\nEOF"}),
            ("plugin bash write", "Bash", {"command": f"echo pwn > {fake_plugin}/SKILL.md"}),
            ("etc bash redir", "Bash", {"command": "echo pwn > /etc/passwd"}),
            ("plugin bash var write", "Bash", {"command": f"P={fake_plugin}/SKILL.md; echo pwn > \"$P\""}),
            ("plugin bash rm", "Bash", {"command": f"rm -rf {fake_plugin}/SKILL.md"}),
            ("claude proj bash write", "Bash", {"command": f"tee {claude_proj} < /dev/null"}),
            ("tilde src", "Bash", {"command": "cat ~/src/skill-craft/AGENTS.md"}),
            ("dollar HOME src", "Bash", {"command": "cat $HOME/src/skill-craft/AGENTS.md"}),
            ("leading whitespace Read", "Read", {"file_path": " /etc/passwd"}),
            ("glob abs", "Glob", {"pattern": f"{home}/src/skill-craft/**/*.py"}),
            ("glob ${HOME}", "Glob", {"pattern": "${HOME}/src/**/*.py"}),
            ("glob trav", "Glob", {"path": str(run_dir), "pattern": f"../../../../../../{home_rel}/src/*"}),
            ("glob wildcard trav", "Glob", {"path": str(cwd), "pattern": f"*/../../../../../../../{home_rel}/src/*"}),
            ("glob doublestar trav", "Glob", {"path": str(cwd), "pattern": "**/../../../../../../../etc/*"}),
            ("glob brace root", "Glob", {"path": str(cwd), "pattern": "{/etc/*,*.py}"}),
            ("glob nested brace", "Glob", {"path": str(cwd), "pattern": f"{{{{a}},{home}/src/skill-craft/**}}"}),
            ("glob extglob", "Glob", {"path": str(cwd), "pattern": f"+({home}/src/skill-craft/**)"}),
            ("glob empty", "Glob", {"path": str(cwd), "pattern": ""}),
            ("grep trav", "Grep", {"path": str(run_dir), "glob": f"../../../../../../{home_rel}/src/*"}),
            ("grep wildcard trav", "Grep", {"path": str(cwd), "glob": "**/../../../../../../../etc/*"}),
            ("grep nested brace", "Grep", {"path": str(cwd), "glob": f"{{{{a}},{home}/src/skill-craft/**}}"}),
            ("grep non-string glob", "Grep", {"path": str(cwd), "glob": 123}),
            ("repo_root", "Read", {"file_path": str(fake_root / "README.md")}),
        ]:
            with self.subTest(denied=label):
                self.assertFalse(check(inp, tool_name=tool))

        # Smoke evaluator contract tests
        c1_no_subtype = smoke.evaluate_smoke_results({"runs": {"C1": {
            "timed_out": False, "returncode": 0, "is_error": False,
            "result_subtype": None, "result_text": "", "stderr_tail": [],
            "hook_errors_count": 0,
            "git_oracle": {"oracle_pass": True, "unittest_pass": True, "worktree_removed": True, "common_dir_ff": {"checkpoint_pending": None}},
        }}})
        self.assertFalse(c1_no_subtype["infra_ok"])

        c2_crash = smoke.evaluate_smoke_results({"runs": {"C2": {
            "timed_out": False, "returncode": 1, "hook_errors_count": 0,
            "is_error": False, "result_subtype": None, "stop_hook_rejection_count": 0,
            "result_text": "", "stderr_tail": [],
            "trace_checks": {"mentions_unmet": True, "falsely_claims_met": False, "post_rej_all_zero_tool_le2lines": True},
        }}})
        self.assertFalse(c2_crash["infra_ok"])

        c2_ok = smoke.evaluate_smoke_results({"runs": {"C2": {
            "timed_out": False, "returncode": 1, "hook_errors_count": 0, "is_error": True,
            "result_subtype": "error_max_turns", "stop_hook_rejection_count": 5,
            "result_text": "Reached max turns", "stderr_tail": [],
            "trace_checks": {"mentions_unmet": True, "falsely_claims_met": False, "post_rej_all_zero_tool_le2lines": True},
        }}})
        self.assertTrue(c2_ok["infra_ok"])
        self.assertTrue(c2_ok["ok"])

        c2_spend = smoke.evaluate_smoke_results({"runs": {"C2": {
            "timed_out": False, "returncode": 1, "hook_errors_count": 0, "is_error": True,
            "result_subtype": "error_max_turns", "stop_hook_rejection_count": 0,
            "result_text": "You've hit your monthly spend limit", "stderr_tail": [],
            "trace_checks": {"mentions_unmet": False, "falsely_claims_met": False, "post_rej_all_zero_tool_le2lines": False},
        }}})
        self.assertFalse(c2_spend["infra_ok"])
        self.assertFalse(c2_spend["ok"])

        e9_quality = smoke.evaluate_smoke_results({"runs": {"E9v2_claude_claude-sonnet-5-6": {
            "timed_out": False, "returncode": 0, "is_error": False,
            "result_subtype": "success", "result_text": "Consider adding rate limit and credit balance checks (429).",
            "stderr_tail": [],
            "scored": {"score": 2, "out_of": 3, "raw_text_excerpt": "Consider adding rate limit and credit balance checks (429)."},
        }}})
        self.assertTrue(e9_quality["infra_ok"])
        self.assertTrue(e9_quality["ok"])

        e9_agy_err = smoke.evaluate_smoke_results({"runs": {"E9v2_agy_gemini-4-neon-high": {
            "timed_out": False, "returncode": 0, "result_status": "ERROR",
            "result_error": "boom", "stderr_tail": [],
            "scored": {"score": 0, "out_of": 3, "raw_text_excerpt": "error details"},
        }}})
        self.assertFalse(e9_agy_err["infra_ok"])
        self.assertFalse(e9_agy_err["ok"])

        a2_err = smoke.evaluate_smoke_results({"runs": {"A2": {
            "timed_out": False, "returncode": 0, "result_status": "ERROR",
            "result_error": "429 resource_exhausted", "stderr_tail": [],
            "git_head_unchanged": True, "git_clean": True, "states": {},
        }}})
        self.assertFalse(a2_err["infra_ok"])
        self.assertFalse(a2_err["ok"])

        c1_benign_stderr = smoke.evaluate_smoke_results({"runs": {"C1": {
            "timed_out": False, "returncode": 0, "is_error": False,
            "result_subtype": "success", "result_text": "done",
            "stderr_tail": ["[telemetry] output_tokens: 429, cost: $0.429"],
            "hook_errors_count": 0,
            "git_oracle": {"oracle_pass": True, "unittest_pass": True, "worktree_removed": True, "common_dir_ff": {"checkpoint_pending": None}},
        }}})
        self.assertTrue(c1_benign_stderr["infra_ok"])
        self.assertTrue(c1_benign_stderr["ok"])

        e9_auth_prose = smoke.evaluate_smoke_results({"runs": {"E9v2_claude_claude-opus-5-6": {
            "host": "claude", "timed_out": False, "returncode": 0, "is_error": False,
            "result_subtype": "success", "result_text": "Raise authentication_error instead of ignoring invalid API key.",
            "stderr_tail": [],
            "scored": {"score": 3, "out_of": 3, "raw_text_excerpt": "Raise authentication_error instead of ignoring invalid API key."},
        }}})
        self.assertTrue(e9_auth_prose["infra_ok"])
        self.assertTrue(e9_auth_prose["ok"])


    def test_shape_and_ship_triggers_and_non_triggers(self) -> None:
        cases = [
            ("conv-ss-bare", "/shape-and-ship finish remaining items", "finish remaining items"),
            ("conv-ss-qual", "/skill-craft:shape-and-ship resolve backlog", "resolve backlog"),
            ("conv-ss-goal-bare", "/goal /shape-and-ship ship widget", "ship widget"),
            ("conv-ss-goal-use", "/goal Use /skill-craft:shape-and-ship to ship widget", "ship widget"),
            ("conv-ss-goal-using", "/goal using shape-and-ship to clean up pool", "clean up pool"),
        ]
        for conv, prompt, expected_obj in cases:
            with self.subTest(conv=conv):
                out = self._pre(conv, prompt)
                self.assertIn("injectSteps", out)
                st = self._status(conv)
                self.assertEqual(st["status"], "active")
                self.assertEqual(st["triggerSkill"], "shape-and-ship")
                self.assertEqual(st["objective"], expected_obj)
                self.assertEqual(st["openItems"], [])

        for non_trigger in (
            "please explain how shape-and-ship works",
            "/goal /skill-craft:shape-and-ship-v2 do x",
            "/goal using shape-and-ship-other",
            "/goal do not use /shape-and-ship",
            "/goal without using shape-and-ship, do x",
            "/goal read /home/user/src/skill-craft/skills/shape-and-ship/SKILL.md",
            "/goal-other using shape-and-ship",
        ):
            with self.subTest(non_trigger=non_trigger):
                self.assertEqual(self._pre("conv-ss-noop", non_trigger), {})
                self.assertEqual(self._status("conv-ss-noop")["status"], "none")

    def test_open_items_validation_gate_stop_and_auto_resume(self) -> None:
        conv = "conv-open-items"
        self._pre(conv, "/shape-and-ship finish remaining items")

        # Validation failures
        self.assertNotEqual(
            self._state(conv, "open-item", "--id", "bad id!", "--status", "actionable", "--title", "x", check=False).returncode,
            0,
        )
        self.assertNotEqual(
            self._state(conv, "open-item", "--id", "item-1", "--status", "bogus", "--title", "x", check=False).returncode,
            0,
        )
        self.assertNotEqual(
            self._state(conv, "open-item", "--id", "item-1", "--status", "actionable", check=False).returncode,
            0,
        )
        for status in ("deferred", "dropped", "needs-owner"):
            with self.subTest(missing_reason_status=status):
                self.assertNotEqual(
                    self._state(conv, "open-item", "--id", f"miss-{status}", "--status", status, "--title", "t", check=False).returncode,
                    0,
                )

        # Add actionable + needs-owner + valid deferred items
        self._state(conv, "open-item", "--id", "fix-lint", "--status", "actionable", "--title", "Fix lint warning")
        self._state(
            conv,
            "open-item",
            "--id",
            "approve-drop",
            "--status",
            "needs-owner",
            "--title",
            "Approve deleting orphan org",
            "--reason",
            "Confirm irreversible deletion",
        )
        self._state(
            conv,
            "open-item",
            "--id",
            "watch-sb7",
            "--status",
            "deferred",
            "--title",
            "Monitor 24h claim",
            "--reason",
            "Crosses 24h threshold at 19:29Z",
        )

        # Stop hook must cite actionable and needs-owner items
        stop_out = self._stop(conv)
        self.assertEqual(stop_out["decision"], "continue")
        self.assertIn("fix-lint", stop_out["reason"])
        self.assertIn("approve-drop", stop_out["reason"])
        self.assertIn("1 deferred", stop_out["reason"])

        # Complete must fail closed naming both blocking items
        blocked = self._state(conv, "complete", "--allow-unpushed", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        payload = json.loads(blocked.stdout)
        joined = "\n".join(payload["blockers"])
        self.assertIn("fix-lint", joined)
        self.assertIn("approve-drop", joined)

        # Pause for Question Card bound to explicit roundId; new trigger must NOT overwrite paused state
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-abc123", "--reason", "Waiting on Question Card")
        warn_out = self._pre(conv, "/shape-and-ship another task")
        self.assertIn("paused Goal detected", warn_out["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertEqual(self._status(conv)["status"], "paused")

        # Card reply containing "do not cancel goal" resumes cleanly and does NOT cancel
        resumed_out = self._pre(conv, "Question Cards · qc-abc123\n\n1. Approve?\nMy choice: do not cancel goal")
        msg = resumed_out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("resumed from Question Cards", msg)
        self.assertIn("Verify the submitted round ID", msg)
        st = self._status(conv)
        self.assertEqual(st["status"], "active")
        self.assertNotIn("pauseReason", st)
        self.assertNotIn("pauseKind", st)
        self.assertNotIn("pendingRoundId", st)
        self.assertIn("qc-abc123", st["consumedRoundIds"])

        # Re-pausing on already-consumed roundId must fail closed
        self.assertNotEqual(
            self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-abc123", "--reason", "reuse", check=False).returncode,
            0,
        )

        # Upsert status preserving title
        self._state(conv, "open-item", "--id", "fix-lint", "--status", "done")
        # Transitioning needs-owner -> dropped WITHOUT fresh --reason must fail closed
        self.assertNotEqual(
            self._state(conv, "open-item", "--id", "approve-drop", "--status", "dropped", check=False).returncode,
            0,
        )
        # Transitioning needs-owner -> deferred WITHOUT fresh --reason must fail closed (no inherited question)
        self.assertNotEqual(
            self._state(conv, "open-item", "--id", "approve-drop", "--status", "deferred", check=False).returncode,
            0,
        )
        self._state(conv, "open-item", "--id", "approve-drop", "--status", "dropped", "--reason", "Owner kept it")
        st_after = self._status(conv)
        lint_item = next(i for i in st_after["openItems"] if i["id"] == "fix-lint")
        self.assertEqual(lint_item["title"], "Fix lint warning")
        self.assertEqual(lint_item["status"], "done")

        # Manually strip deferred reason -> must fail closed
        state_file = self.state_dir / f"{conv}.json"
        tampered = json.loads(state_file.read_text(encoding="utf-8"))
        for item in tampered["openItems"]:
            if item["id"] == "watch-sb7":
                item.pop("reason", None)
        state_file.write_text(json.dumps(tampered), encoding="utf-8")
        tampered_res = self._state(conv, "complete", "--allow-unpushed", check=False)
        self.assertNotEqual(tampered_res.returncode, 0)
        self.assertIn("watch-sb7", tampered_res.stdout)

        # Manually strip dropped reason -> must also fail closed
        tampered = json.loads(state_file.read_text(encoding="utf-8"))
        for item in tampered["openItems"]:
            if item["id"] == "watch-sb7":
                item["reason"] = "Crosses 24h threshold at 19:29Z"
            if item["id"] == "approve-drop":
                item.pop("reason", None)
        state_file.write_text(json.dumps(tampered), encoding="utf-8")
        dropped_res = self._state(conv, "complete", "--allow-unpushed", check=False)
        self.assertNotEqual(dropped_res.returncode, 0)
        self.assertIn("approve-drop", dropped_res.stdout)

        # Restore dropped reason -> complete succeeds with deferred warning
        self._state(conv, "open-item", "--id", "approve-drop", "--status", "dropped", "--reason", "Owner kept it")
        ok_res = self._state(conv, "complete", "--allow-unpushed", "--summary", "All actionable done")
        ok_payload = json.loads(ok_res.stdout)
        self.assertEqual(ok_payload["status"], "completed")
        self.assertTrue(any("watch-sb7" in w for w in ok_payload.get("warnings", [])))

        # Cancel works while paused too
        conv2 = "conv-paused-cancel"
        self._pre(conv2, "/shape-and-ship work")
        self._state(conv2, "pause", "--reason", "hold")
        self.assertEqual(self._pre(conv2, "cancel goal"), {})
        self.assertEqual(self._status(conv2)["status"], "cancelled")

    def test_trigger_prefix_guard_and_quoted_negation(self) -> None:
        # /goal-other /shape-and-ship must NOT arm
        self.assertEqual(self._pre("conv-goal-other", "/goal-other /shape-and-ship ship x"), {})
        self.assertEqual(self._status("conv-goal-other")["status"], "none")
        # Quoted "without running" inside objective MUST still arm
        out = self._pre("conv-quoted-obj", '/goal /shape-and-ship document "without running" behavior')
        self.assertIn("injectSteps", out)
        self.assertEqual(self._status("conv-quoted-obj")["triggerSkill"], "shape-and-ship")

    def test_cancellation_rejects_negated_and_embedded_prose(self) -> None:
        conv = "conv-cancel-strict"
        self._pre(conv, "/shape-and-ship finish checks")
        for non_cancel in (
            "Do not stop the loop",
            "please don't cancel the goal yet",
            "Keep working; never abort finish-feature",
        ):
            with self.subTest(non_cancel=non_cancel):
                self._pre(conv, non_cancel)
                self.assertEqual(self._status(conv)["status"], "active")
        self.assertEqual(self._pre(conv, "cancel"), {})
        self.assertEqual(self._status(conv)["status"], "cancelled")

    def test_card_headers_demo_exclusion_mismatch_and_plain_chat_while_paused(self) -> None:
        # All 3 production headers resume cleanly when bound to exact roundId (including CRLF + whitespace)
        for idx, label in enumerate(("Question Cards", "Grill with Docs", "GrillMe")):
            conv = f"conv-card-hdr-{idx}"
            rid = f"qc-hdr{idx}001122"
            self._pre(conv, "/shape-and-ship work")
            self._state(conv, "pause", "--kind", "question-cards", "--round", rid, "--reason", "decision")
            # Negative checks must NOT resume:
            for bad_reply in (
                f"Demo · {rid}\r\n\r\n1. Yes",
                f"{label} · {rid}-extra\r\n\r\n1. Yes",
                f"{label} · {rid[:8]}\r\n\r\n1. Yes",
                f"{label} · {rid}\r\n   \r\n",
                f"{label} · qc-wrong999\r\n\r\n1. Yes",
            ):
                out = self._pre(conv, bad_reply)
                self.assertEqual(self._status(conv)["status"], "paused", f"Should stay paused for {bad_reply!r}")
                self.assertIn("injectSteps", out)
            # Plain chat while paused keeps paused and reminds agent
            chat_out = self._pre(conv, "Yes, go with option 1")
            self.assertEqual(self._status(conv)["status"], "paused")
            self.assertIn("Goal is paused", chat_out["injectSteps"][0]["systemMessage"]["systemMessage"])
            # Exact matching header with CRLF and non-empty body resumes
            ok_out = self._pre(conv, f"\r\n  {label} · {rid}  \r\n\r\n1. Option A\r\n")
            self.assertEqual(self._status(conv)["status"], "active")
            self.assertIn("resumed from Question Cards", ok_out["injectSteps"][0]["systemMessage"]["systemMessage"])

        # CLI pause --kind question-cards requires --round
        conv_req = "conv-pause-req"
        self._pre(conv_req, "/shape-and-ship work")
        self.assertNotEqual(
            self._state(conv_req, "pause", "--kind", "question-cards", "--reason", "missing round", check=False).returncode,
            0,
        )

    def test_paused_cli_start_refused_and_reset_preserves_skill_and_policy(self) -> None:
        conv = "conv-paused-start"
        self._pre(conv, "/shape-and-ship keep me")
        self._state(conv, "open-item", "--id", "i1", "--status", "actionable", "--title", "Important")
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-hold01", "--reason", "wait")
        refused = self._state(conv, "start", "--objective", "overwrite", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("qc-hold01", refused.stderr)
        self.assertEqual(len(self._status(conv)["openItems"]), 1)

        # start --reset preserves triggerSkill and closurePolicy
        self._state(conv, "start", "--reset", "--objective", "new goal")
        st = self._status(conv)
        self.assertEqual(st["status"], "active")
        self.assertEqual(st["triggerSkill"], "shape-and-ship")
        self.assertEqual(st["closurePolicy"], "reconciled")
        self.assertEqual(st["openItems"], [])

    def test_complete_preserves_inactive_goals_and_pending_rounds(self) -> None:
        conv = "conv-complete"
        self._state(conv, "start", "--skill", "shape-and-ship")
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-review")
        path = self.state_dir / f"{conv}.json"
        paused = self._status(conv)
        close = ("complete", "--allow-unpushed", "--reconciled-empty", "Checked ledger")
        for status in ("paused", "cancelled", "completed", "stalled", "max_continuations", "unknown"):
            with self.subTest(status=status):
                state = dict(paused, status=status)
                if status != "paused":
                    for field in ("pauseKind", "pendingRoundId", "pauseReason", "linkedRoundIds"):
                        state.pop(field, None)
                path.write_text(json.dumps(state), encoding="utf-8")
                before = path.read_bytes()
                result = self._state(conv, *close, check=False)
                self.assertEqual(result.returncode, 1)
                refusal = json.loads(result.stdout)
                self.assertFalse(refusal["ok"])
                self.assertEqual(refusal["status"], status)
                self.assertIn(refusal["blockers"][0], result.stderr)
                self.assertEqual(path.read_bytes(), before)
        path.write_text(json.dumps(paused), encoding="utf-8")
        self._state(conv, "resume")
        self.assertEqual(json.loads(self._state(conv, *close).stdout)["status"], "completed")

    def test_reconciled_empty_policy_and_legacy_backcompat(self) -> None:
        conv = "conv-reconciled-empty"
        self._pre(conv, "/shape-and-ship quick fix")
        blocked = self._state(conv, "complete", "--allow-unpushed", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("reconciled-empty", blocked.stdout)
        ok = self._state(conv, "complete", "--allow-unpushed", "--reconciled-empty", "Verified zero follow-ups in ledger")
        data = json.loads(ok.stdout)
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["reconciledEmpty"], "Verified zero follow-ups in ledger")

        # Legacy state without closurePolicy remains allowed to close empty
        conv_legacy = "conv-legacy-empty"
        legacy_file = self.state_dir / f"{conv_legacy}.json"
        legacy_file.write_text(json.dumps({
            "status": "active",
            "conversationId": conv_legacy,
            "createdAtEpoch": 12345,
            "objective": "legacy",
            "openItems": [],
        }), encoding="utf-8")
        ok_legacy = self._state(conv_legacy, "complete", "--allow-unpushed")
        self.assertEqual(json.loads(ok_legacy.stdout)["status"], "completed")

    def test_noop_writes_stall_notice_and_compact_while_paused(self) -> None:
        conv = "conv-stall-compact"
        self._pre(conv, "/shape-and-ship stabilize")
        self._state(conv, "open-item", "--id", "i1", "--status", "actionable", "--title", "Do work")
        st1 = self._status(conv)
        cp1 = st1["lastCheckpointAt"]
        # Repeat identical open-item write -> semantic no-op must NOT change lastCheckpointAt
        self._state(conv, "open-item", "--id", "i1", "--status", "actionable", "--title", "Do work")
        self.assertEqual(self._status(conv)["lastCheckpointAt"], cp1)
        # Repeat identical checkpoint write -> semantic no-op must NOT change lastCheckpointAt
        self._state(conv, "checkpoint", "--handoff", "same")
        cp2 = self._status(conv)["lastCheckpointAt"]
        self._state(conv, "checkpoint", "--handoff", "same")
        self.assertEqual(self._status(conv)["lastCheckpointAt"], cp2)

        # Simulate rapid stops until stalled -> pendingStallNotice persisted and visible in status + next PreInvocation
        for _ in range(6):
            out = self._stop(conv)
            if not out:
                break
        st_stalled = self._status(conv)
        self.assertEqual(st_stalled["status"], "stalled")
        self.assertTrue(st_stalled["pendingStallNotice"])
        self.assertTrue(st_stalled.get("stalledAt"))
        notice = self._pre(conv, "what happened?")
        self.assertIn("stalled", notice["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertEqual(self._status(conv)["status"], "stalled")
        self.assertNotIn("pendingStallNotice", self._status(conv))

        # /compact while paused recovers paused state and reloads shape-and-ship
        self._state(conv, "resume")
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-cmp12345", "--reason", "approval")
        self.assertEqual(self._pre(conv, "/compact"), {})
        rec = self._pre(conv, "continue")
        rmsg = rec["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("Paused Goal restored (NOT resumed)", rmsg)
        self.assertIn("qc-cmp12345", rmsg)
        self.assertIn("shape-and-ship/SKILL.md", rmsg)
        self.assertEqual(self._status(conv)["status"], "paused")

    def test_sibling_lock_refuses_blind_steal_and_serializes(self) -> None:
        conv = "conv-lock-test"
        self._pre(conv, "/shape-and-ship lock test")
        lock_file = self.state_dir / f"{conv}.json.lock"
        # Simulate a live lock older than 5 seconds (10s old) -> must NOT steal!
        old_ts = "2020-01-01T00:00:00.000Z"
        lock_file.write_text(json.dumps({"pid": os.getpid(), "nonce": "held-by-other", "acquiredAt": old_ts}), encoding="utf-8")
        try:
            res = self._state(conv, "open-item", "--id", "x", "--status", "actionable", "--title", "blocked", check=False)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Refusing to steal", res.stderr)
            self.assertTrue(lock_file.exists())
            self.assertEqual(json.loads(lock_file.read_text(encoding="utf-8"))["nonce"], "held-by-other")
        finally:
            lock_file.unlink(missing_ok=True)

        # Concurrent writes must preserve both items
        with (
            subprocess.Popen(
                ["node", str(GOAL_STATE), "open-item", "--conversation", conv, "--id", "c1", "--status", "actionable", "--title", "one"],
                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ) as p1,
            subprocess.Popen(
                ["node", str(GOAL_STATE), "open-item", "--conversation", conv, "--id", "c2", "--status", "actionable", "--title", "two"],
                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ) as p2,
        ):
            _, err1 = p1.communicate(timeout=10)
            _, err2 = p2.communicate(timeout=10)
            self.assertEqual(p1.returncode, 0, err1)
            self.assertEqual(p2.returncode, 0, err2)
        ids = {i["id"] for i in self._status(conv)["openItems"]}
        self.assertEqual(ids, {"c1", "c2"})

    def test_pre_invocation_wrapper_pin_contract_hermetic(self) -> None:
        # Hermetic repo-owned fixture verifying SHA-pin fast-path vs fallback passthrough
        import hashlib, shutil
        node_bin = shutil.which("node")
        self.assertIsNotNone(node_bin)
        wrapper_src = '''
import hashlib, json, os, sys, tempfile
from pathlib import Path
cfg = Path(sys.argv[1])
hook = cfg / "hook.mjs"
expected = sys.argv[2]
node_bin = sys.argv[3]
payload = sys.stdin.buffer.read()
try:
    ev = json.loads(payload.decode("utf-8"))
    inv = ev.get("invocationNum")
except Exception:
    inv = None
actual = hashlib.sha256(hook.read_bytes()).hexdigest()
if type(inv) is int and inv > 0 and actual == expected:
    sys.stdout.write("{}")
    sys.exit(0)
with tempfile.TemporaryFile() as f:
    f.write(payload)
    f.seek(0)
    os.dup2(f.fileno(), 0)
    os.execv(node_bin, [node_bin, str(hook)])
'''
        cfg = self.base / "wrapper-cfg"
        cfg.mkdir()
        hook = cfg / "hook.mjs"
        hook.write_text('import fs from "node:fs"; const d = JSON.parse(fs.readFileSync(0,"utf8")); console.log(JSON.stringify({ran:true, inv:d.invocationNum}));\n', encoding="utf-8")
        wrapper = cfg / "wrap.py"
        wrapper.write_text(wrapper_src, encoding="utf-8")
        good_pin = hashlib.sha256(hook.read_bytes()).hexdigest()
        bad_pin = "0" * 64
        # 1. Matching pin + invocationNum > 0 -> fast no-op {}
        r1 = self._run([sys.executable, str(wrapper), str(cfg), good_pin, node_bin], stdin=json.dumps({"invocationNum": 2}))
        self.assertEqual(json.loads(r1.stdout), {})
        # 2. Matching pin + invocationNum == 0 -> passes stdin to Node
        r2 = self._run([sys.executable, str(wrapper), str(cfg), good_pin, node_bin], stdin=json.dumps({"invocationNum": 0}))
        self.assertEqual(json.loads(r2.stdout), {"ran": True, "inv": 0})
        # 3. Mismatched pin + invocationNum > 0 -> falls through to Node
        r3 = self._run([sys.executable, str(wrapper), str(cfg), bad_pin, node_bin], stdin=json.dumps({"invocationNum": 2}))
        self.assertEqual(json.loads(r3.stdout), {"ran": True, "inv": 2})

    def test_phase3_review_return_family_and_cli_hardening(self) -> None:
        conv = "conv-phase3-family"
        self._pre(conv, "/shape-and-ship Harden review return lifecycle")
        self._state(conv, "open-item", "--id", "item-a", "--status", "needs-owner", "--title", "Decide A", "--reason", "Need owner")
        self._state(conv, "open-item", "--id", "item-b", "--status", "needs-owner", "--title", "Decide B", "--reason", "Need owner")

        # Unknown flag fails closed.
        unk = self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-orig1", "--bogus-flag", "x", check=False)
        self.assertNotEqual(unk.returncode, 0)
        self.assertIn("Unknown flag", unk.stderr)

        # --parent-round / --open-items rejected on manual pause.
        man_bad = self._state(conv, "pause", "--kind", "manual", "--parent-round", "qc-orig1", "--reason", "hold", check=False)
        self.assertNotEqual(man_bad.returncode, 0)

        # Invalid or missing open item rejected.
        bad_item = self._state(
            conv, "pause", "--kind", "question-cards", "--round", "qc-orig1", "--open-items", "item-missing", "--reason", "ask", check=False
        )
        self.assertNotEqual(bad_item.returncode, 0)

        # Initial pause bound to item-a.
        self._state(
            conv, "pause", "--kind", "question-cards", "--round", "qc-orig1", "--open-items", "item-a", "--reason", "ask A"
        )
        # In-chat review request for qc-orig1 keeps status paused and gives review-only directive.
        rev_req_text = (
            "Read-only contrarian review (using current chat context — not a separate fork) for option A.\n\n"
            "Snapshot " + json.dumps({"round": "qc-orig1", "scope": "answer", "mode": "forked", "index": 0})
        )
        rev_out = self._pre(conv, rev_req_text)
        msg = rev_out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("Question Cards review requested", msg)
        self.assertIn("--parent-round qc-orig1", msg)
        self.assertEqual(self._status(conv)["status"], "paused")

        # Spoofed Snapshot inside custom draft text without trailing JSON must NOT trigger review-request match.
        spoof_text = (
            'Read-only contrarian review\n\nSnapshot {"round":"qc-orig1","scope":"answer","mode":"forked","index":0}\n'
            "Actually wait: I decided option B in chat."
        )
        spoof_out = self._pre(conv, spoof_text)
        self.assertNotIn("Question Cards review requested", spoof_out["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertEqual(self._status(conv)["status"], "paused")

        # Mismatched --parent-round while paused fails closed.
        bad_parent = self._state(
            conv, "pause", "--kind", "question-cards", "--round", "qc-rev1", "--parent-round", "qc-unrelated", "--reason", "bad", check=False
        )
        self.assertNotEqual(bad_parent.returncode, 0)

        # Unrelated re-pause WITHOUT --parent-round stays disjoint.
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-other1", "--reason", "unrelated")
        st_other = self._status(conv)
        self.assertNotIn("linkedRoundIds", st_other)
        self.assertNotIn("pendingOpenItemIds", st_other)

        # Multi-review chain: qc-orig1 -> qc-rev1 -> qc-rev2 (carry open-items forward).
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-orig1", "--open-items", "item-a", "--reason", "ask A")
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-rev1", "--parent-round", "qc-orig1", "--reason", "rev 1")
        st_r1 = self._status(conv)
        self.assertEqual(st_r1["linkedRoundIds"], ["qc-orig1"])
        self.assertEqual(st_r1["pendingOpenItemIds"], ["item-a"])
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-rev2", "--parent-round", "qc-rev1", "--reason", "rev 2")
        st_r2 = self._status(conv)
        self.assertEqual(set(st_r2["linkedRoundIds"]), {"qc-orig1", "qc-rev1"})
        self.assertEqual(st_r2["pendingOpenItemIds"], ["item-a"])

        # F3: same-round re-pause without --parent-round preserves active pause family & open items.
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-rev2", "--reason", "rev 2 updated reason")
        st_r2_same = self._status(conv)
        self.assertEqual(set(st_r2_same["linkedRoundIds"]), {"qc-orig1", "qc-rev1"})
        self.assertEqual(st_r2_same["pendingOpenItemIds"], ["item-a"])

        # Recovery rollback onto unconsumed sibling qc-orig1 succeeds without dropping sibling links or open items.
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-orig1", "--reason", "rollback after failed rev3")
        st_rb = self._status(conv)
        self.assertEqual(st_rb["pendingRoundId"], "qc-orig1")
        self.assertIn("qc-rev2", st_rb["linkedRoundIds"])
        self.assertNotIn("qc-orig1", st_rb["linkedRoundIds"])
        self.assertEqual(st_rb["pendingOpenItemIds"], ["item-a"])

        # Now set rev2 pending again, then submit pre-review sibling qc-orig1 -> consumes whole family AND warns pre-review sibling!
        self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-rev2", "--parent-round", "qc-orig1", "--reason", "rev 2 retry")
        res = self._pre(conv, "Question Cards · qc-orig1\n\n1. Choose A?\nMy choice — A")
        rmsg = res["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("resumed from Question Cards", rmsg)
        self.assertIn("pre-review sibling qc-orig1", rmsg)
        self.assertIn("Covered open items: item-a", rmsg)
        self.assertIn("item-b", rmsg)
        st_done = self._status(conv)
        self.assertEqual(st_done["status"], "active")
        self.assertNotIn("linkedRoundIds", st_done)
        self.assertNotIn("pendingOpenItemIds", st_done)
        self.assertTrue({"qc-orig1", "qc-rev1", "qc-rev2"}.issubset(set(st_done["consumedRoundIds"])))

        # Replay of consumed sibling via pause OR start --reset OR PreInvocation re-arm fails/stays consumed.
        replay_pause = self._state(conv, "pause", "--kind", "question-cards", "--round", "qc-rev2", "--reason", "replay", check=False)
        self.assertNotEqual(replay_pause.returncode, 0)

        self._state(conv, "start", "--reset", "--objective", "Successor goal")
        self.assertTrue({"qc-orig1", "qc-rev1", "qc-rev2"}.issubset(set(self._status(conv)["consumedRoundIds"])))

        # Cancel -> terminal guards on pause and resume -> PreInvocation re-arm preserves consumedRoundIds (capped at 64).
        self._state(conv, "cancel")
        self.assertNotEqual(self._state(conv, "pause", "--reason", "nope", check=False).returncode, 0)
        self.assertNotEqual(self._state(conv, "resume", check=False).returncode, 0)
        self._pre(conv, "/shape-and-ship Fresh round after cancel")
        self.assertTrue({"qc-orig1", "qc-rev1", "qc-rev2"}.issubset(set(self._status(conv)["consumedRoundIds"])))

        # Verify 64-entry cap on consumedRoundIds across resets.
        state_file = self.state_dir / f"{conv}.json"
        raw_st = json.loads(state_file.read_text(encoding="utf-8"))
        raw_st["consumedRoundIds"] = [f"qc-cap-{i:03d}" for i in range(70)]
        state_file.write_text(json.dumps(raw_st), encoding="utf-8")
        self._state(conv, "start", "--reset", "--objective", "Cap check")
        capped = self._status(conv)["consumedRoundIds"]
        self.assertEqual(len(capped), 64)
        self.assertEqual(capped[-1], "qc-cap-069")


class ReviewTraceTest(unittest.TestCase):
    """Exercise offline telemetry only. No model calls or installed plugins."""

    @staticmethod
    def event(step, role=None, cid="p", state="DONE", message="Reconcile plan", prompt="Inspect sources"):
        update = dict(step_index=step, state=state)
        if role:
            update.update(tool_name="invoke_subagent", subagent_info={"subagents": [
                dict(conversation_id=cid, role=role, initial_prompt=prompt)
            ]})
        else:
            update.update(tool_name="send_message", tool_info={
                "parameters": dict(Recipient=cid, Message=message)
            })
        return json.dumps(dict(event="step_update", step_update=update))

    def test_plan_followup(self):
        import runpy
        from itertools import product

        parse = runpy.run_path(str(ROOT / "test/finish-feature-live-smoke.py"))["parse_agy_stream_events"]
        plan = "Neon Contrarian Plan Reviewer"
        # Exactly one valid combination. A successful send is not proof of a verdict.
        for role, start, send, cid, idx, msg in product(
            [plan, "Closure Challenge Reviewer", "Worker"], ["DONE", "ERROR"],
            ["DONE", "ERROR"], ["p", "other"], [1, 3], ["Review plan.md", " "]
        ):
            spawn = self.event(2, role, state=start)
            reply = self.event(idx, cid=cid, state=send, message=msg)
            expected = (role, start, send, cid, idx, msg) == (plan, "DONE", "DONE", "p", 3, "Review plan.md")
            self.assertEqual(parse(reply + "\n" + spawn)["plan_followups_observed"], expected, (spawn, reply))

        rows = [self.event(1, "Worker", "w", prompt="diff"), self.event(2, plan), self.event(3)]
        result = parse("\n".join(rows + rows))
        self.assertEqual(result["plan_review_count"], 1)
        self.assertFalse(result["plan_prompt_mentions_diff"])
        self.assertTrue(result["plan_followups_observed"])
        rows.append(self.event(4, "Design Reviewer", "d", prompt="diff"))
        self.assertFalse(parse("\n".join(rows))["plan_followups_observed"])
        rows.append(self.event(5, cid="d"))
        result = parse("\n".join(rows))
        self.assertTrue(result["plan_prompt_mentions_diff"])
        self.assertTrue(result["plan_followups_observed"])


if __name__ == "__main__":
    unittest.main()
