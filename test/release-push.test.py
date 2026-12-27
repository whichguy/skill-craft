#!/usr/bin/env python3
"""The release guard must prevent publication when any precondition fails."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/release-push.py"
SECRET = "synthetic-secret"
REFRESH_FAILURE_MARKER = "host refresh failed after push:"
FAIL_ASSET_CLEANUP = f"""
import runpy, sys, tempfile
from unittest.mock import patch

with patch.object(tempfile.TemporaryDirectory, "cleanup", side_effect=OSError({SECRET!r})):
    runpy.run_path(sys.argv.pop(1), run_name="__main__")
"""


class ReleasePushTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="release-push-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "candidate"
        self.remote = self.root / "remote.git"
        self.home = self.root / "home"
        self.home.mkdir()
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith("GIT_")}
        self.env.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / "config"))
        self.git(self.root, "init", "--bare", str(self.remote))
        self.git(self.root, "init", "-b", "main", str(self.repo))
        self.git(self.repo, "config", "user.name", "Release Test")
        self.git(self.repo, "config", "user.email", "release@example.invalid")
        self.git(self.repo, "config", "commit.gpgsign", "false")
        (self.repo / "data").write_text("base\n")
        self.git(self.repo, "add", "data")
        self.git(self.repo, "commit", "-m", "base")
        self.base = self.git(self.repo, "rev-parse", "HEAD")
        self.git(self.repo, "remote", "add", "origin", str(self.remote))
        self.git(self.repo, "push", "origin", "HEAD:refs/heads/main")
        (self.repo / "data").write_text("candidate\n")
        self.git(self.repo, "commit", "-am", "candidate")
        self.head = self.git(self.repo, "rev-parse", "HEAD")
        self.tree = self.git(self.repo, "rev-parse", "HEAD^{tree}")

    def git(self, cwd, *args):
        result = subprocess.run(["git", *args], cwd=cwd, env=self.env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def invoke(self, *extra, checks=None, env=None, bootstrap=None):
        commands = checks if checks is not None else [[sys.executable, "-c", "pass"]]
        python = [sys.executable, "-c", bootstrap] if bootstrap else [sys.executable]
        argv = [*python, str(SCRIPT), "--repo", str(self.repo),
                "--expected-head", self.head, "--expected-tree", self.tree,
                "--expected-base", self.base]
        for command in commands:
            argv.extend(["--check", json.dumps(command)])
        return subprocess.run([*argv, *extra], env=env or self.env, capture_output=True,
                              text=True, timeout=30)

    def remote_head(self):
        return self.git(self.remote, "rev-parse", "refs/heads/main")

    def assert_blocked(self, result, *, expected_remote=None):
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.remote_head(), expected_remote or self.base)

    def assert_post_push_blocked(self, result, phase, tags, *, refresh_failed=False):
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.remote_head(), self.head)
        self.assertNotIn(SECRET, result.stderr)
        self.assertEqual(REFRESH_FAILURE_MARKER in result.stderr, refresh_failed)
        receipt = json.loads(result.stderr.splitlines()[-1])
        self.assertEqual(set(receipt), {"status", "error", "head", "tree", "failed_phase", "completed_release_tags"})
        self.assertEqual(receipt["status"], "blocked")
        self.assertEqual(receipt["head"], self.head)
        self.assertEqual(receipt["tree"], self.tree)
        self.assertEqual(receipt["failed_phase"], phase)
        self.assertEqual(receipt["completed_release_tags"], tags)

    def test_pushes_exact_candidate_after_success(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt["status"], "pushed")
        self.assertEqual(receipt["head"], self.head)
        self.assertEqual(self.remote_head(), self.head)

    def test_failed_check_stops_following_check_and_push(self):
        marker = self.root / "must-not-run"
        result = self.invoke(checks=[[sys.executable, "-c", "raise SystemExit(7)"],
                                    [sys.executable, "-c", f"open({str(marker)!r}, 'w').close()"]])
        self.assert_blocked(result)
        self.assertFalse(marker.exists())
        self.assertIn("check 1 failed (7)", result.stderr)

    def test_wrong_head_and_tree_block_before_checks(self):
        for option, value in (("--expected-head", self.base), ("--expected-tree", self.base)):
            with self.subTest(option=option):
                self.assert_blocked(self.invoke(option, value))

    def test_dirty_tracked_untracked_and_staged_checkouts_block(self):
        (self.repo / "data").write_text("dirty\n")
        self.assert_blocked(self.invoke())
        self.git(self.repo, "add", "data")
        self.assert_blocked(self.invoke())
        self.git(self.repo, "reset", "--hard", self.head)
        (self.repo / "new-file").write_text("dirty\n")
        self.assert_blocked(self.invoke())

    def test_check_mutation_of_files_or_head_blocks(self):
        self.assert_blocked(self.invoke(checks=[[sys.executable, "-c", "open('data', 'w').write('mutation')"]]))
        self.git(self.repo, "reset", "--hard", self.head)
        self.assert_blocked(self.invoke(checks=[["git", "reset", "--hard", self.base]]))

    def divergent_commit(self):
        # Manufacture a valid sibling commit without moving the candidate checkout.
        return self.git(self.repo, "commit-tree", "-m", "concurrent", "-p", self.base, self.tree)

    def publish_divergent(self):
        other = self.divergent_commit()
        self.git(self.repo, "push", "origin", f"{other}:refs/heads/main")
        return other

    def test_remote_advance_before_or_during_checks_blocks(self):
        other = self.publish_divergent()
        self.assert_blocked(self.invoke(), expected_remote=other)
        self.git(self.remote, "update-ref", "refs/heads/main", self.base)
        result = self.invoke(checks=[["git", "push", "origin", f"{other}:refs/heads/main"]])
        self.assert_blocked(result, expected_remote=other)

    def test_push_race_is_rejected_without_force(self):
        other = self.divergent_commit()
        hook = self.repo / ".git/hooks/pre-push"
        # Hook runs after the guard's remote check; publish a sibling first.
        hook.write_text("#!/bin/sh\n" +
                        f"git -c core.hooksPath=/dev/null push origin {other}:refs/heads/main >&2\n")
        hook.chmod(0o755)
        self.assert_blocked(self.invoke(), expected_remote=other)

    def test_multiple_push_destinations_refuse(self):
        self.git(self.repo, "config", "--add", "remote.origin.pushurl", str(self.remote))
        self.git(self.repo, "config", "--add", "remote.origin.pushurl", str(self.root / "other.git"))
        self.assert_blocked(self.invoke())

    def test_git_context_override_refuses(self):
        env = dict(self.env, GIT_INDEX_FILE=str(self.root / "other-index"))
        self.assert_blocked(self.invoke(env=env))

    def test_missing_checks_and_shell_string_refuse(self):
        self.assert_blocked(self.invoke(checks=[]))
        self.assert_blocked(self.invoke(checks=["git status; git push"]))

    def _prepare_release_candidate(
        self, *, shiploop_ver="1.0.0", sc_ver="5.0.0", gemini_ver="5.0.0", bad_sha=False,
        codex_hooks=False,
    ):
        scripts_src = Path(__file__).resolve().parents[1] / "scripts"
        (self.repo / "scripts").mkdir(exist_ok=True)
        for name in ("antigravity-zip.py", "gemini-archive.py"):
            (self.repo / "scripts" / name).write_text(
                (scripts_src / name).read_text(encoding="utf-8"), encoding="utf-8"
            )
        (self.repo / "LICENSE").write_text("MIT\n", encoding="utf-8")
        (self.repo / "README.md").write_text("# Fixture\n", encoding="utf-8")

        specs = [
            ("shiploop", shiploop_ver, "shiploop", "2.21.8"),
            ("skill-craft", sc_ver, "c-plan", "1.0.0"),
        ]
        (self.repo / "catalog").mkdir(exist_ok=True)
        (self.repo / "catalog" / "plugins.json").write_text(
            json.dumps({
                "marketplace": {"name": "whichguy", "displayName": "Skill Craft", "description": "fixture",
                                "owner": {"name": "whichguy", "url": "https://github.com/whichguy"}},
                "geminiExtension": {"name": "skill-craft", "version": gemini_ver, "description": "fixture"},
                "plugins": [
                    {"name": pname, "displayName": pname, "version": pver, "description": "fixture",
                     "icon": f"catalog/assets/{pname}.png", "featuredSkills": [leaf],
                     "suggestedPrompts": ["Run"], "skills": [leaf]}
                    for pname, pver, leaf, _ in specs
                ],
                "internalSkills": [],
            }, indent=2) + "\n",
            encoding="utf-8",
        )
        (self.repo / "gemini-extension.json").write_text(
            json.dumps({"name": "skill-craft", "version": gemini_ver, "description": "fixture"}) + "\n",
            encoding="utf-8",
        )

        mp_plugins = []
        shas = {}
        for pname, pver, leaf, lver in specs:
            pkg = self.repo / "plugins" / pname
            (pkg / ".antigravity-plugin").mkdir(parents=True, exist_ok=True)
            (pkg / ".antigravity-plugin" / "plugin.json").write_text(
                json.dumps({"name": pname, "displayName": pname, "version": pver, "description": "fixture"}) + "\n",
                encoding="utf-8",
            )
            (pkg / "skills" / leaf).mkdir(parents=True, exist_ok=True)
            (pkg / "skills" / leaf / "SKILL.md").write_text(
                f"---\nname: {leaf}\nversion: {lver}\n---\n",
                encoding="utf-8",
            )
            sha_out = subprocess.run(
                [sys.executable, "-B", str(self.repo / "scripts" / "antigravity-zip.py"), "--source", str(pkg), "--sha256"],
                capture_output=True, text=True, check=True,
            ).stdout.strip()
            shas[pname] = sha_out
            mp_plugins.append({
                "name": pname,
                "version": pver,
                "source": {
                    "type": "archive",
                    "url": f"https://github.com/whichguy/skill-craft/releases/download/{pname}-v{pver}/{pname}-{pver}.zip",
                    "sha256": ("0" * 64) if (bad_sha and pname == "skill-craft") else sha_out,
                },
            })

        (self.repo / ".antigravity-plugin").mkdir(exist_ok=True)
        (self.repo / ".antigravity-plugin" / "marketplace.json").write_text(
            json.dumps({"name": "whichguy", "plugins": mp_plugins}) + "\n",
            encoding="utf-8",
        )
        gem_sha = subprocess.run(
            [sys.executable, "-B", str(self.repo / "scripts" / "gemini-archive.py"), "--root", str(self.repo), "--sha256"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        shas["gemini"] = gem_sha
        self.git(self.repo, "add", "-A")
        hook_token = ", plugin:shiploop-hooks@1.0.0" if codex_hooks else ""
        self.git(
            self.repo, "commit", "-q",
            "-m", f"release: shiploop {shiploop_ver}, skill-craft {sc_ver}",
            "-m", (f"Skill-Craft-Release: plugin:shiploop@{shiploop_ver}, plugin:skill-craft@{sc_ver}, "
                   f"gemini@{gemini_ver}{hook_token}"),
        )
        self.head = self.git(self.repo, "rev-parse", "HEAD")
        self.tree = self.git(self.repo, "rev-parse", "HEAD^{tree}")
        return shas

    def _write_fake_gh(self, *, release_exists=False, fail_tag=None, asset_digest=None, view_error=None,
                       draft=False, tag_sha=None, failures=None, asset_digests=None):
        gh_log = self.root / "gh-calls.jsonl"
        state_path = self.root / "gh-state.json"
        state_path.write_text(json.dumps({"releases": {}, "tags": {}, "writes": [],
                                          "failures": failures or {}}), encoding="utf-8")
        fake_gh = self.root / "gh"
        fake_gh.write_text(
            f"""#!{sys.executable} -B
import hashlib, json, sys
from pathlib import Path
args = sys.argv[1:]
state_path = Path({str(state_path)!r})
state = json.loads(state_path.read_text(encoding="utf-8"))
def save(): state_path.write_text(json.dumps(state), encoding="utf-8")
def missing():
    print("gh: Not Found (HTTP 404)", file=sys.stderr)
    raise SystemExit(1)
with Path({str(gh_log)!r}).open("a", encoding="utf-8") as log:
    log.write(json.dumps(args) + "\\n")
if args[:2] == ["api", "repos/whichguy/skill-craft"]:
    print(json.dumps({{"full_name": "whichguy/skill-craft", "permissions": {{"push": True}}}}))
    raise SystemExit(0)
if args[:1] == ["api"] and any(a.endswith("/releases?per_page=100") for a in args):
    print(json.dumps([list(state["releases"].values())]))
    raise SystemExit(0)
if args[:1] == ["api"] and any("/releases/tags/" in a for a in args):
    tag = next(a for a in args if "/releases/tags/" in a).rsplit("/", 1)[-1]
    if {view_error!r}:
        print({view_error!r}, file=sys.stderr)
        raise SystemExit(1)
    if tag not in state["releases"] and {release_exists!r}:
        name = {{"shiploop-v1.0.0": "shiploop-1.0.0.zip", "skill-craft-v5.0.0": "skill-craft-5.0.0.zip",
                "gemini-v5.0.0": "skill-craft-gemini-5.0.0.tar.gz"}}.get(tag)
        digest = ({asset_digests!r} or {{}}).get(tag, {asset_digest!r})
        assets = [{{"name": name, "state": "uploaded", "digest": digest}}] if name and digest else []
        state["releases"][tag] = {{"tag_name": tag, "draft": {draft!r}, "assets": assets}}
        state["tags"][tag] = {{"ref": "refs/tags/" + tag, "object": {{"type": "commit", "sha": {tag_sha or self.head!r}}}}}
        save()
    if tag not in state["releases"]: missing()
    print(json.dumps(state["releases"][tag]))
    raise SystemExit(0)
if args[:1] == ["api"] and any("/git/ref/tags/" in a for a in args):
    tag = next(a for a in args if "/git/ref/tags/" in a).rsplit("/", 1)[-1]
    if tag not in state["tags"] and {release_exists!r}:
        state["tags"][tag] = {{"ref": "refs/tags/" + tag, "object": {{"type": "commit", "sha": {tag_sha or self.head!r}}}}}
        save()
    if tag not in state["tags"]: missing()
    print(json.dumps(state["tags"][tag]))
    raise SystemExit(0)
if args[:2] == ["release", "download"]:
    tag, name = args[2], args[args.index("-p") + 1]
    record = state["releases"].get(tag, {{}})
    asset = next((a for a in record.get("assets", []) if a.get("name") == name), None)
    if not asset or "bytes_hex" not in asset: raise SystemExit(44)
    sys.stdout.buffer.write(bytes.fromhex(asset["bytes_hex"]))
    raise SystemExit(0)
if args[:2] in (["release", "create"], ["release", "upload"]):
    tag, asset = args[2], Path(args[3])
    assert asset.is_file(), f"missing asset: {{asset}}"
    state["writes"].append({{"action": args[1], "tag": tag, "asset": asset.name}})
    failures = state["failures"].get(tag, [])
    if failures:
        failure = failures.pop(0)
        state["failures"][tag] = failures
        if failure == "lost_ack":
            payload = asset.read_bytes()
            state["releases"][tag] = {{"tag_name": tag, "draft": False, "assets": [
                {{"name": asset.name, "state": "uploaded", "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
                  "bytes_hex": payload.hex()}}]}}
            state["tags"][tag] = {{"ref": "refs/tags/" + tag, "object": {{"type": "commit", "sha": {self.head!r}}}}}
        save()
        print("gh: Bad Gateway (HTTP 502)", file=sys.stderr)
        raise SystemExit(1)
    if tag == {fail_tag!r}:
        print({(REFRESH_FAILURE_MARKER + " " + SECRET)!r}, file=sys.stderr)
        raise SystemExit(42)
    payload = asset.read_bytes()
    record = state["releases"].setdefault(tag, {{"tag_name": tag, "draft": False, "assets": []}})
    if args[1] == "create":
        target = args[args.index("--target") + 1]
        state["tags"][tag] = {{"ref": "refs/tags/" + tag, "object": {{"type": "commit", "sha": target}}}}
    record["draft"] = False
    record["assets"] = [a for a in record.get("assets", []) if a.get("name") != asset.name]
    record["assets"].append({{"name": asset.name, "state": "uploaded",
                             "digest": "sha256:" + hashlib.sha256(payload).hexdigest(), "bytes_hex": payload.hex()}})
    save()
    raise SystemExit(0)
raise SystemExit(2)
""",
            encoding="utf-8",
        )
        fake_gh.chmod(0o755)
        env = dict(self.env, GH_BIN=str(fake_gh))
        return env, gh_log

    def test_github_release_creates_and_safely_fills_missing_asset(self):
        # The Codex-only companion must not produce a fourth archive or upload.
        shas = self._prepare_release_candidate(codex_hooks=True)
        env, gh_log = self._write_fake_gh(release_exists=False)
        res = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env)
        self.assertEqual(res.returncode, 0, res.stderr)
        receipt = json.loads(res.stdout)
        rels = {r["tag"]: r for r in receipt["github_releases"]}
        self.assertEqual(set(rels), {"shiploop-v1.0.0", "skill-craft-v5.0.0", "gemini-v5.0.0"})
        self.assertEqual(rels["shiploop-v1.0.0"]["action"], "created")
        self.assertFalse(rels["shiploop-v1.0.0"]["latest"])
        self.assertEqual(rels["shiploop-v1.0.0"]["asset"], "shiploop-1.0.0.zip")
        self.assertEqual(rels["shiploop-v1.0.0"]["sha256"], shas["shiploop"])
        self.assertFalse(rels["skill-craft-v5.0.0"]["latest"])
        self.assertEqual(rels["skill-craft-v5.0.0"]["sha256"], shas["skill-craft"])
        self.assertTrue(rels["gemini-v5.0.0"]["latest"])
        self.assertEqual(rels["gemini-v5.0.0"]["asset"], "skill-craft-gemini-5.0.0.tar.gz")
        self.assertEqual(rels["gemini-v5.0.0"]["sha256"], shas["gemini"])
        calls = [json.loads(line) for line in gh_log.read_text(encoding="utf-8").splitlines()]
        create_calls = [c for c in calls if c[:2] == ["release", "create"]]
        expected_assets = {
            "shiploop-v1.0.0": "shiploop-1.0.0.zip",
            "skill-craft-v5.0.0": "skill-craft-5.0.0.zip",
            "gemini-v5.0.0": "skill-craft-gemini-5.0.0.tar.gz",
        }
        self.assertEqual(len(create_calls), 3)
        self.assertEqual({c[2]: Path(c[3]).name for c in create_calls}, expected_assets)
        ship_call = next(c for c in create_calls if c[2] == "shiploop-v1.0.0")
        self.assertIn("--latest=false", ship_call)
        gem_call = next(c for c in create_calls if c[2] == "gemini-v5.0.0")
        self.assertIn("--latest", gem_call)

        # Existing tag/release has a missing asset, so a non-clobbering upload is safe.
        self.git(self.remote, "update-ref", "refs/heads/main", self.base)
        env2, gh_log2 = self._write_fake_gh(release_exists=True)
        gh_log2.unlink()
        res2 = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env2)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        rels2 = json.loads(res2.stdout)["github_releases"]
        self.assertTrue(all(r["action"] == "uploaded" for r in rels2))
        calls2 = [json.loads(line) for line in gh_log2.read_text(encoding="utf-8").splitlines()]
        upload_calls = [c for c in calls2 if c[:2] == ["release", "upload"]]
        self.assertEqual(len(upload_calls), 3)
        self.assertEqual({c[2]: Path(c[3]).name for c in upload_calls}, expected_assets)
        self.assertTrue(all("--clobber" not in c for c in upload_calls))

    def test_matching_existing_asset_is_skipped_and_draft_is_rejected(self):
        shas = self._prepare_release_candidate()
        digests = {"shiploop-v1.0.0": "sha256:" + shas["shiploop"],
                   "skill-craft-v5.0.0": "sha256:" + shas["skill-craft"],
                   "gemini-v5.0.0": "sha256:" + shas["gemini"]}
        env, _ = self._write_fake_gh(release_exists=True, asset_digests=digests)
        result = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((self.root / "gh-state.json").read_text())["writes"], [])
        self.git(self.remote, "update-ref", "refs/heads/main", self.base)
        env, _ = self._write_fake_gh(release_exists=True, draft=True, asset_digests=digests)
        result = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ambiguous_release", result.stderr)
        self.assertEqual(self.remote_head(), self.head)  # post-push checks are after the branch push
        state = json.loads((self.root / "gh-state.json").read_text())
        self.assertEqual(state["writes"], [])

    def test_release_tag_for_different_commit_is_rejected_without_upload(self):
        self._prepare_release_candidate()
        env, _ = self._write_fake_gh(release_exists=True, tag_sha=self.base)
        result = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads((self.root / "gh-state.json").read_text())["writes"], [])

    def test_recovery_reconciles_lost_create_ack_without_repeating_write(self):
        self._prepare_release_candidate()
        tag = "skill-craft-v5.0.0"
        env, _ = self._write_fake_gh(failures={tag: ["lost_ack"]})
        result = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft",
                             "--recover-upload", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        state = json.loads((self.root / "gh-state.json").read_text())
        self.assertEqual([w["tag"] for w in state["writes"]].count(tag), 1)
        self.assertEqual(state["tags"][tag]["object"]["sha"], self.head)
        self.assertEqual(state["releases"][tag]["assets"][0]["digest"],
                         "sha256:" + json.loads(result.stdout)["github_releases"][1]["sha256"])

    def test_recovery_retries_proven_missing_asset_once(self):
        self._prepare_release_candidate()
        tag = "skill-craft-v5.0.0"
        env, _ = self._write_fake_gh(release_exists=True, failures={tag: ["transient"]})
        result = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft",
                             "--recover-upload", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        state = json.loads((self.root / "gh-state.json").read_text())
        self.assertEqual([w["tag"] for w in state["writes"]].count(tag), 2)
        self.assertEqual(state["releases"][tag]["assets"][0]["state"], "uploaded")

    def test_github_release_sha_mismatch_blocks_before_push(self):
        self._prepare_release_candidate(bad_sha=True)
        env, gh_log = self._write_fake_gh(release_exists=False)
        res = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env)
        self.assert_blocked(res)
        self.assertIn("sha256", res.stderr)
        receipt = json.loads(res.stderr.splitlines()[-1])
        self.assertEqual(set(receipt), {"status", "error"})
        self.assertFalse(gh_log.exists())

    def test_release_view_permission_failure_does_not_attempt_create_and_receipt_is_safe(self):
        self._prepare_release_candidate()
        env, gh_log = self._write_fake_gh(view_error=f"(HTTP 403) {SECRET}")
        result = self.invoke("--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(SECRET, result.stderr)
        self.assertIn('"stage": "view"', result.stderr)
        self.assertIn('"category": "http_403"', result.stderr)
        calls = [json.loads(line) for line in gh_log.read_text().splitlines()]
        self.assertFalse(any(c[:2] == ["release", "create"] for c in calls))

    def test_second_asset_upload_failure_reports_only_completed_tag_and_keeps_primary_error(self):
        self._prepare_release_candidate()
        env, gh_log = self._write_fake_gh(release_exists=True, fail_tag="skill-craft-v5.0.0")
        res = self.invoke(
            "--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env, bootstrap=FAIL_ASSET_CLEANUP
        )
        self.assert_post_push_blocked(res, "github_release_upload", ["shiploop-v1.0.0"])
        calls = [json.loads(line) for line in gh_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([c[2] for c in calls if c[:2] == ["release", "upload"]],
                         ["shiploop-v1.0.0", "skill-craft-v5.0.0"])

    def test_asset_cleanup_failure_reports_completed_tags(self):
        self._prepare_release_candidate()
        env, _ = self._write_fake_gh()
        res = self.invoke(
            "--github-release", "require", "--github-repo", "whichguy/skill-craft", env=env, bootstrap=FAIL_ASSET_CLEANUP
        )
        self.assert_post_push_blocked(res, "asset_cleanup", ["shiploop-v1.0.0", "skill-craft-v5.0.0", "gemini-v5.0.0"])

    def _release_with_workflow(self):
        workflow = self.repo / ".github" / "workflows" / "ci.yml"
        workflow.parent.mkdir(parents=True, exist_ok=True)
        workflow.write_text("name: ci\n", encoding="utf-8")
        self._prepare_release_candidate()

    def _fake_ci_gh(self, states, *, existing=False, on_view=None):
        """A gh whose full run reports `states` in turn (the last one repeats) once dispatched."""
        log, flag, count = self.root / "gh-calls.jsonl", self.root / "dispatched", self.root / "views"
        if existing:
            flag.write_text("yes")
        self._write_fake_gh()
        fake = self.root / "gh"
        release_fake = self.root / "release-gh"
        fake.replace(release_fake)
        fake.write_text(
            f"""#!{sys.executable} -B
import json, os, subprocess, sys
from pathlib import Path
args = sys.argv[1:]
if args[0] in ("api", "release"):
    os.execv({str(release_fake)!r}, [{str(release_fake)!r}, *args])
with Path({str(log)!r}).open("a", encoding="utf-8") as out:
    out.write(json.dumps(args) + "\\n")
flag, count = Path({str(flag)!r}), Path({str(count)!r})
states = {states!r}
head = {self.head!r}
if args[:2] == ["workflow", "run"]:
    flag.write_text("yes")
    raise SystemExit(0)
if args[:2] == ["run", "list"] and "schedule" in args:
    print(json.dumps([{{"headSha": "0" * 40, "status": "completed", "conclusion": "failure",
                       "createdAt": "2026-12-21T22:08:05Z", "url": "https://example.invalid/runs/1"}}]))
    raise SystemExit(0)
if args[:2] == ["run", "list"]:
    last = states[-1]
    print(json.dumps([{{"databaseId": 7, "headSha": head, "displayTitle": "CI workflow_dispatch release",
                       "status": last["status"] if {existing!r} else "in_progress",
                       "conclusion": last["conclusion"] if {existing!r} else "",
                       "url": "https://example.invalid/runs/7"}}] if flag.exists() else []))
    raise SystemExit(0)
if args[:2] == ["run", "view"]:
    seen = int(count.read_text()) if count.exists() else 0
    count.write_text(str(seen + 1))
    hook = {on_view!r}
    if hook:
        subprocess.run(hook, check=True)
    print(json.dumps(dict(states[min(seen, len(states) - 1)], headSha=head)))
    raise SystemExit(0)
raise SystemExit(2)
""",
            encoding="utf-8",
        )
        fake.chmod(0o755)
        return dict(self.env, GH_BIN=str(fake))

    def _gh_calls(self):
        log = self.root / "gh-calls.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def _candidate_refs(self):
        return self.git(self.remote, "for-each-ref", "--format=%(refname)", "refs/heads/release-candidate")

    def _release(self, env, *extra):
        return self.invoke("--github-repo", "whichguy/skill-craft", "--ci-poll", "0", *extra, env=env)

    GREEN = {"status": "completed", "conclusion": "success", "jobs": [{"name": "full / fast", "status": "completed",
                                                                       "conclusion": "success"}]}
    RUNNING = {"status": "in_progress", "conclusion": "", "jobs": []}

    def test_release_waits_for_green_full_ci_then_pushes_and_drops_the_candidate_branch(self):
        self._release_with_workflow()
        env = self._fake_ci_gh([self.RUNNING, self.GREEN])
        res = self._release(env)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.remote_head(), self.head)
        self.assertEqual(json.loads(res.stdout)["ci"]["run_id"], 7)
        calls = self._gh_calls()
        dispatch = next(c for c in calls if c[:2] == ["workflow", "run"])
        self.assertEqual(dispatch[dispatch.index("--ref") + 1], "release-candidate/" + self.head[:12])
        self.assertIn("tier=release", dispatch)
        order = [c[:2] for c in calls]
        self.assertLess(order.index(["run", "view"]), order.index(["release", "create"]))
        self.assertEqual(self._candidate_refs(), "")

    def test_first_red_job_blocks_publication_before_the_run_ends(self):
        self._release_with_workflow()
        red = {"status": "in_progress", "conclusion": "", "jobs": [{"name": "full / fast", "status": "completed",
                                                                    "conclusion": "failure"}]}
        res = self._release(self._fake_ci_gh([red]))
        self.assert_blocked(res)
        self.assertIn("full / fast", res.stderr)
        self.assertNotIn(["release", "create"], [c[:2] for c in self._gh_calls()])
        self.assertNotEqual(self._candidate_refs(), "")  # the run still needs its commit

    def test_unfinished_ci_times_out_without_publishing(self):
        self._release_with_workflow()
        res = self._release(self._fake_ci_gh([self.RUNNING]), "--ci-timeout", "0.5")
        self.assert_blocked(res)
        self.assertIn("a rerun resumes the wait", res.stderr)
        self.assertNotEqual(self._candidate_refs(), "")

    def test_reused_green_run_keeps_unowned_ref_even_at_same_commit(self):
        self._release_with_workflow()
        ref = "refs/heads/release-candidate/" + self.head[:12]
        self.git(self.repo, "push", "origin", self.head + ":" + ref)
        res = self._release(self._fake_ci_gh([self.GREEN], existing=True))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self._candidate_refs(), ref)

    def test_unowned_candidate_cannot_be_advanced_before_dispatch(self):
        self._release_with_workflow()
        ref = "refs/heads/release-candidate/" + self.head[:12]
        self.git(self.repo, "push", "origin", self.base + ":" + ref)
        res = self._release(self._fake_ci_gh([self.GREEN]))
        self.assert_blocked(res)
        self.assertEqual(self.git(self.remote, "rev-parse", ref), self.base)
        self.assertNotIn(["workflow", "run"], [c[:2] for c in self._gh_calls()])

    def test_cleanup_leaves_an_owned_candidate_that_moved(self):
        self._release_with_workflow()
        ref = "refs/heads/release-candidate/" + self.head[:12]
        peer = self.git(self.repo, "commit-tree", self.tree, "-p", self.head, "-m", "peer")
        hook = ["git", "-C", str(self.repo), "push", "-q", "origin", peer + ":" + ref]
        res = self._release(self._fake_ci_gh([self.GREEN], on_view=hook))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.remote_head(), self.head)
        self.assertEqual(self.git(self.remote, "rev-parse", ref), peer)
        self.assertIn("could not delete", res.stderr)

    def test_same_commit_without_a_matched_run_does_not_confer_ownership(self):
        self._release_with_workflow()
        ref = "refs/heads/release-candidate/" + self.head[:12]
        self.git(self.repo, "push", "origin", self.head + ":" + ref)
        res = self._release(self._fake_ci_gh([self.GREEN]))
        self.assert_blocked(res)
        self.assertEqual(self._candidate_refs(), ref)
        self.assertNotIn(["workflow", "run"], [c[:2] for c in self._gh_calls()])

    def test_an_earlier_green_full_run_of_the_commit_is_reused(self):
        self._release_with_workflow()
        res = self._release(self._fake_ci_gh([self.GREEN], existing=True))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn(["workflow", "run"], [c[:2] for c in self._gh_calls()])

    def test_a_failed_full_run_of_the_commit_blocks_and_a_red_daily_run_is_reported(self):
        self._release_with_workflow()
        failed = {"status": "completed", "conclusion": "failure", "jobs": []}
        env = self._fake_ci_gh([failed], existing=True)
        fake = self.root / "gh"
        fake.write_text(fake.read_text().replace("CI workflow_dispatch release", "CI workflow_dispatch full"))
        res = self._release(env)
        self.assert_blocked(res)
        self.assertIn("a full CI run", res.stderr)
        self.assertNotIn(["workflow", "run"], [c[:2] for c in self._gh_calls()])
        self.assertIn("latest daily full run failure", res.stderr)

    def test_a_remote_that_moves_while_ci_runs_blocks_publication(self):
        self._release_with_workflow()
        other = self.git(self.repo, "commit-tree", self.base + "^{tree}", "-p", self.base, "-m", "peer")
        hook = ["git", "-C", str(self.repo), "push", "-q", "origin", other + ":refs/heads/main"]
        res = self._release(self._fake_ci_gh([self.RUNNING], on_view=hook))
        self.assert_blocked(res, expected_remote=other)
        self.assertIn("moved while CI ran", res.stderr)
        self.assertNotIn(["release", "create"], [c[:2] for c in self._gh_calls()])

    def test_an_earlier_release_commit_without_its_own_run_blocks_publication(self):
        self._release_with_workflow()
        (self.repo / "data").write_text("fix after a red release\n")
        self.git(self.repo, "commit", "-qam", "fix")
        self.head = self.git(self.repo, "rev-parse", "HEAD")
        self.tree = self.git(self.repo, "rev-parse", "HEAD^{tree}")
        res = self._release(self._fake_ci_gh([self.GREEN]))
        self.assert_blocked(res)
        self.assertIn("never had its own CI run", res.stderr)
        self.assertEqual(self._gh_calls(), [])

    def test_a_failed_status_read_does_not_end_the_wait(self):
        self._release_with_workflow()
        once = self.root / "failed-once"
        flaky = [sys.executable, "-c",
                 f"import pathlib,sys; p=pathlib.Path({str(once)!r}); seen=p.exists(); p.touch(); sys.exit(0 if seen else 1)"]
        res = self._release(self._fake_ci_gh([self.GREEN], on_view=flaky))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.remote_head(), self.head)

    def test_ci_never_skips_the_gate_and_require_needs_the_workflow(self):
        self._release_with_workflow()
        res = self._release(self._fake_ci_gh([self.RUNNING]), "--ci", "never")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn(["run", "list"], [c[:2] for c in self._gh_calls()])
        self.git(self.remote, "update-ref", "refs/heads/main", self.base)
        self.git(self.repo, "rm", "-q", ".github/workflows/ci.yml")
        self.git(self.repo, "commit", "-q", "-m", "drop workflow")
        self.head = self.git(self.repo, "rev-parse", "HEAD")
        self.tree = self.git(self.repo, "rev-parse", "HEAD^{tree}")
        self.assert_blocked(self._release(self._fake_ci_gh([self.GREEN]), "--ci", "require"))

    def _commit_fake_refresh(self, body):
        (self.repo / "scripts").mkdir(exist_ok=True)
        (self.repo / "scripts" / "release-refresh.py").write_text(body, encoding="utf-8")
        self.git(self.repo, "add", "scripts/release-refresh.py")
        self.git(self.repo, "commit", "-q", "-m", "chore: stub refresh")
        self.head = self.git(self.repo, "rev-parse", "HEAD")
        self.tree = self.git(self.repo, "rev-parse", "HEAD^{tree}")

    def test_refresh_hosts_flag_runs_release_refresh_after_push(self):
        refresh_log = self.root / "refresh-args.json"
        self._commit_fake_refresh(
            f"""import json, sys
from pathlib import Path
Path({str(refresh_log)!r}).write_text(json.dumps(sys.argv[1:]), encoding="utf-8")
print(json.dumps({{"status": "refreshed", "hosts": {{"claude": {{"status": "ok"}}}}}}))
"""
        )

        res = self.invoke("--refresh-hosts", "--refresh-host", "claude", "--allow-live")
        self.assertEqual(res.returncode, 0, res.stderr)
        receipt = json.loads(res.stdout)
        self.assertEqual(receipt["host_refresh"]["status"], "refreshed")
        recorded = json.loads(refresh_log.read_text(encoding="utf-8"))
        self.assertIn("--host", recorded)
        self.assertIn("claude", recorded)
        self.assertIn("--allow-live", recorded)
        self.assertEqual(self.remote_head(), self.head)


    def test_refresh_refusal_preserves_marker_without_diagnostics(self):
        self._commit_fake_refresh(
            f"import sys\nprint({SECRET!r})\nprint({SECRET!r}, file=sys.stderr)\nraise SystemExit(42)\n"
        )
        res = self.invoke("--refresh-hosts")
        self.assert_post_push_blocked(res, "host_refresh", [], refresh_failed=True)

    def test_refresh_timeout_after_side_effect_does_not_claim_refusal_or_retry(self):
        effects = self.root / "refresh-effects"
        self._commit_fake_refresh(
            f"with open({str(effects)!r}, 'a', encoding='utf-8') as stream:\n    stream.write('refreshed\\n')\n"
        )
        bootstrap = f"""
import runpy, subprocess, sys
from unittest.mock import patch

real_run = subprocess.run

def run(argv, **kwargs):
    completed = real_run(argv, **kwargs)
    if any(arg.endswith("/scripts/release-refresh.py") for arg in argv):
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"], stderr={SECRET!r})
    return completed

with patch.object(subprocess, "run", run):
    runpy.run_path(sys.argv.pop(1), run_name="__main__")
"""
        res = self.invoke("--refresh-hosts", bootstrap=bootstrap)
        self.assert_post_push_blocked(res, "host_refresh", [])
        self.assertEqual(effects.read_text(encoding="utf-8"), "refreshed\n")

    def test_unknown_refresh_failure_does_not_emit_refusal_marker(self):
        self._commit_fake_refresh("raise AssertionError('refresh should never run')\n")
        res = self.invoke("--refresh-hosts", "--refresh-repo", str(self.root / SECRET))
        self.assert_post_push_blocked(res, "host_refresh", [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
