#!/usr/bin/env python3
"""Hermetic unit tests for finish-feature/scripts/evidence-diff.mjs."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "finish-feature" / "scripts" / "evidence-diff.mjs"


class EvidenceDiffTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="ff-evidence-diff-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")
        }
        self.env.update(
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
        self._commit(self.repo, {"app.py": "v1\n", "other.py": "o1\n"}, "init")
        self._run(["git", "-C", str(self.repo), "push", "-u", "origin", "main"])

    def _run(self, argv: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(argv, cwd=str(self.base), env=self.env, capture_output=True, text=True, check=check)

    def _commit(self, repo: Path, files: dict[str, str], msg: str) -> str:
        for rel, content in files.items():
            fp = repo / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(content, encoding="utf-8")
            self._run(["git", "-C", str(repo), "add", "--", rel])
        self._run(["git", "-C", str(repo), "commit", "-m", msg])
        return self._run(["git", "-C", str(repo), "rev-parse", "HEAD"]).stdout.strip()

    def _diff(self, *args: str, repo: Path | None = None, check: bool = True) -> tuple[int, dict]:
        proc = self._run(
            ["node", str(SCRIPT), "--repo", str(repo or self.repo), *args, "--json"],
            check=check,
        )
        return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}

    def test_same_commit_and_identical_tree(self) -> None:
        sha1 = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        rc, res = self._diff("--tested", sha1)
        self.assertEqual(rc, 0)
        self.assertEqual(res["verdict"], "SAME_COMMIT")
        self.assertTrue(res["provesEquivalence"])

        # Empty commit produces different SHA with identical tree.
        self._run(["git", "-C", str(self.repo), "commit", "--allow-empty", "-m", "msg only"])
        sha2 = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        rc, res = self._diff("--tested", sha1, "--candidate", sha2)
        self.assertEqual(rc, 0)
        self.assertEqual(res["verdict"], "IDENTICAL_TREE")
        self.assertTrue(res["provesEquivalence"])

    def test_dirty_worktree_detected_for_head_branch_and_explicit_sha(self) -> None:
        sha = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        (self.repo / "dirty.txt").write_text("untracked\n", encoding="utf-8")
        for args in (
            ("--tested", sha),
            ("--tested", sha, "--candidate", "HEAD"),
            ("--tested", sha, "--candidate", "main"),
            ("--tested", sha, "--candidate", sha),
        ):
            _, res = self._diff(*args)
            self.assertEqual(res["verdict"], "DIRTY_WORKTREE", msg=str(args))
            self.assertFalse(res["provesEquivalence"])
            self.assertIn("dirty.txt", res["dirtyFiles"])

    def test_main_moved_feature_unchanged_and_shared_input_risk(self) -> None:
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "feat"])
        tested = self._commit(self.repo, {"app.py": "v2\n"}, "feat")

        self._run(["git", "-C", str(self.repo), "checkout", "main"])
        self._commit(self.repo, {"other.py": "o2\n", "package.json": "{}\n"}, "main advance")
        self._run(["git", "-C", str(self.repo), "push", "origin", "main"])

        self._run(["git", "-C", str(self.repo), "checkout", "feat"])
        self._run(["git", "-C", str(self.repo), "rebase", "origin/main"])
        cand = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()

        _, res = self._diff("--tested", tested, "--candidate", cand)
        self.assertEqual(res["verdict"], "MAIN_MOVED_FEATURE_UNCHANGED")
        self.assertFalse(res["provesEquivalence"])
        self.assertEqual(res["interveningCommits"], 1)
        self.assertIn("other.py", res["interveningFiles"])
        self.assertIn("package.json", res["sharedInputRiskFiles"])
        self.assertEqual(res["overlapFiles"], [])

    def test_feature_changed_overlap_and_special_filename(self) -> None:
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "feat"])
        tested = self._commit(self.repo, {"file with space.txt": "f1\n", "shared.py": "s1\n"}, "feat")

        self._run(["git", "-C", str(self.repo), "checkout", "main"])
        self._commit(self.repo, {"shared.py": "s1-main\n"}, "main edits shared")
        self._run(["git", "-C", str(self.repo), "push", "origin", "main"])

        self._run(["git", "-C", str(self.repo), "checkout", "feat"])
        self._run(["git", "-C", str(self.repo), "merge", "--no-edit", "origin/main"], check=False)
        # Resolve cleanly keeping both lines.
        (self.repo / "shared.py").write_text("s1-merged\n", encoding="utf-8")
        self._run(["git", "-C", str(self.repo), "add", "--", "shared.py"])
        self._run(["git", "-C", str(self.repo), "commit", "--no-edit"])

        _, res = self._diff("--tested", tested)
        self.assertEqual(res["verdict"], "FEATURE_CHANGED")
        self.assertFalse(res["provesEquivalence"])
        self.assertIn("shared.py", res["overlapFiles"])
        self.assertIn("shared.py", res["featureDeltaFiles"])
        self.assertNotIn("file with space.txt", res["featureDeltaFiles"])

    def test_post_land_base_contains_revision_fails_closed_and_explicit_new_base_works(self) -> None:
        base_sha = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "feat"])
        tested = self._commit(self.repo, {"app.py": "v2\n"}, "feat")
        self._run(["git", "-C", str(self.repo), "checkout", "main"])
        onto = self._commit(self.repo, {"other.py": "o2\n"}, "main advance")
        self._run(["git", "-C", str(self.repo), "checkout", "feat"])
        self._run(["git", "-C", str(self.repo), "merge", "--no-edit", "main"])
        landed = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._run(["git", "-C", str(self.repo), "push", "origin", f"{landed}:refs/heads/main"])
        self._run(["git", "-C", str(self.repo), "fetch", "origin", "main"])

        # Without explicit bases, origin/main already contains tested & landed -> fail closed!
        _, closed = self._diff("--tested", tested, "--candidate", landed)
        self.assertEqual(closed["verdict"], "UNKNOWN_REV")
        self.assertEqual(closed["reason"], "base_contains_revision")
        self.assertFalse(closed["provesEquivalence"])

        # Explicit --new-base without --old-base infers oldBase from merge-base(tested, newBase) == base_sha.
        _, explicit = self._diff("--tested", tested, "--candidate", landed, "--new-base", onto)
        self.assertEqual(explicit["verdict"], "MAIN_MOVED_FEATURE_UNCHANGED")
        self.assertEqual(explicit["oldBaseSha"], base_sha)
        self.assertEqual(explicit["newBaseSha"], onto)
        self.assertFalse(explicit["provesEquivalence"])

    def test_unknown_rev_bad_ref_unrelated_and_base_not_ancestor(self) -> None:
        _, bad = self._diff("--tested", "does-not-exist")
        self.assertEqual(bad["verdict"], "UNKNOWN_REV")
        self.assertEqual(bad["reason"], "unresolved_ref")

        old_base = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "feat"])
        tested = self._commit(self.repo, {"app.py": "v2\n"}, "feat")
        cand = self._commit(self.repo, {"app.py": "v3\n"}, "feat2")

        # Supplying reversed bases (both strictly proper ancestors of tested/cand, yet old_base not ancestor of new_base) triggers base_not_ancestor.
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "branch_a", old_base])
        base_a = self._commit(self.repo, {"a.py": "a\n"}, "base_a")
        tested_a = self._commit(self.repo, {"app.py": "v2\n"}, "tested_a")
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "branch_b", old_base])
        base_b = self._commit(self.repo, {"b.py": "b\n"}, "base_b")
        cand_b = self._commit(self.repo, {"app.py": "v3\n"}, "cand_b")
        _, rev_base = self._diff("--tested", tested_a, "--candidate", cand_b, "--old-base", base_a, "--new-base", base_b)
        self.assertEqual(rev_base["verdict"], "UNKNOWN_REV")
        self.assertEqual(rev_base["reason"], "base_not_ancestor")

        # Unrelated orphan commit triggers no_merge_base.
        self._run(["git", "-C", str(self.repo), "checkout", "--orphan", "orphan"])
        self._run(["git", "-C", str(self.repo), "rm", "-rf", "."])
        orphan = self._commit(self.repo, {"alone.txt": "x\n"}, "orphan")
        _, unrel = self._diff("--tested", tested, "--candidate", orphan)
        self.assertEqual(unrel["verdict"], "UNKNOWN_REV")
        self.assertEqual(unrel["reason"], "no_merge_base")

    def test_ambiguous_criss_cross_merge_base_fails_closed(self) -> None:
        # Build classic criss-cross merge between A and B.
        root_sha = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "b1", root_sha])
        b1 = self._commit(self.repo, {"x.txt": "x\n"}, "b1")
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "b2", root_sha])
        b2 = self._commit(self.repo, {"y.txt": "y\n"}, "b2")
        self._run(["git", "-C", str(self.repo), "checkout", "b1"])
        self._run(["git", "-C", str(self.repo), "merge", "--no-edit", b2])
        m1 = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._run(["git", "-C", str(self.repo), "checkout", "b2"])
        self._run(["git", "-C", str(self.repo), "merge", "--no-edit", b1])
        m2 = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "feat", m1])
        tested = self._commit(self.repo, {"f.txt": "1\n"}, "feat")
        _, res = self._diff("--tested", tested, "--candidate", m2, "--base", m2)
        self.assertEqual(res["verdict"], "UNKNOWN_REV")
        self.assertEqual(res["reason"], "ambiguous_merge_base")

    def test_single_explicit_new_base_collapse_and_non_ancestor_explicit_base_fail_closed(self) -> None:
        base_sha = self._run(["git", "-C", str(self.repo), "rev-parse", "HEAD"]).stdout.strip()
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "feat"])
        tested = self._commit(self.repo, {"app.py": "v2\n"}, "tested")
        # Untested follow-up edit lands on origin/main.
        untested = self._commit(self.repo, {"app.py": "v3-untested\n"}, "untested")
        self._run(["git", "-C", str(self.repo), "push", "origin", f"{untested}:refs/heads/main"])
        self._run(["git", "-C", str(self.repo), "fetch", "origin", "main"])

        # Passing post-land origin/main as --new-base without --old-base must NOT emit MAIN_MOVED_FEATURE_UNCHANGED!
        _, collapsed = self._diff("--tested", tested, "--candidate", untested, "--new-base", "origin/main")
        self.assertEqual(collapsed["verdict"], "UNKNOWN_REV")
        self.assertEqual(collapsed["reason"], "base_contains_revision")
        self.assertFalse(collapsed["provesEquivalence"])

        # Explicit --old-base that is not an ancestor of tested must fail closed.
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "side", base_sha])
        side = self._commit(self.repo, {"side.py": "s\n"}, "side")
        _, bad_old = self._diff("--tested", tested, "--candidate", untested, "--old-base", side, "--new-base", base_sha)
        self.assertEqual(bad_old["verdict"], "UNKNOWN_REV")
        self.assertEqual(bad_old["reason"], "base_not_ancestor_of_revision")
        self.assertFalse(bad_old["provesEquivalence"])

        # Follow-up commit C2 on top of landed commit T: isAncestor(T, newBase) must fail closed as base_contains_revision.
        self._run(["git", "-C", str(self.repo), "checkout", "-b", "followup", untested])
        followup = self._commit(self.repo, {"extra.py": "e\n"}, "followup")
        _, anc_collapse = self._diff("--tested", tested, "--candidate", followup, "--old-base", base_sha, "--new-base", untested)
        self.assertEqual(anc_collapse["verdict"], "UNKNOWN_REV")
        self.assertEqual(anc_collapse["reason"], "base_contains_revision")
        self.assertFalse(anc_collapse["provesEquivalence"])


if __name__ == "__main__":
    unittest.main()
