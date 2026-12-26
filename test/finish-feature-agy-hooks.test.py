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
        ]
        for conv, prompt, expected_obj in cases:
            with self.subTest(conv=conv):
                out = self._pre(conv, prompt)
                self.assertIn("injectSteps", out)
                st = self._status(conv)
                self.assertEqual(st["status"], "active")
                self.assertEqual(st["objective"], expected_obj)

        # Non-triggers must not arm (hyphenated suffixes, bare prose, negated using, smart apostrophe, word boundaries)
        for non_trigger in (
            "please explain how finish-feature works",
            "complete using finish-feature",
            "/goal /skill-craft:finish-feature-other do x",
            "/goal /skill-craft:finish-feature-v2 do x",
            "/goal using finish-feature-v2",
            "/goal stop using finish-feature",
            "/goal without using finish-feature, do x",
            "/goal do not ship using finish-feature",
            "/goal don\u2019t use finish-feature",
            "/goal refusing finish-feature",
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
        ok = self._state(conv, "complete", "--summary", "done", check=False)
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
        ok = self._state(conv, "complete", "--allow-unpushed", "--summary", "local-only", check=False)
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
        ok = self._state(conv, "complete", "--summary", "landed", check=False)
        self.assertEqual(ok.returncode, 0, msg=ok.stderr)
        payload = json.loads(ok.stdout)
        self.assertTrue(any("1 commit(s) behind origin/main" in w for w in payload.get("warnings", [])), msg=str(payload))

        # No warning when --allow-unpushed is passed.
        conv2 = "conv-stale-sc-unpushed"
        self._pre(conv2, "/finish-feature local only")
        self._state(conv2, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        ok2 = self._state(conv2, "complete", "--allow-unpushed", "--summary", "local", check=False)
        self.assertEqual(ok2.returncode, 0, msg=ok2.stderr)
        self.assertEqual(json.loads(ok2.stdout).get("warnings", []), [])

        # No warning once startingCheckout is fast-forwarded.
        self._run(["git", "-C", str(self.repo), "merge", "--ff-only", "origin/main"])
        conv3 = "conv-fresh-sc"
        self._pre(conv3, "/finish-feature fresh checkout")
        self._state(conv3, "checkpoint", "--worktree", str(wt), "--starting-checkout", str(self.repo), "--target-ref", "origin/main")
        ok3 = self._state(conv3, "complete", "--summary", "landed", check=False)
        self.assertEqual(ok3.returncode, 0, msg=ok3.stderr)
        self.assertEqual(json.loads(ok3.stdout).get("warnings", []), [])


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
