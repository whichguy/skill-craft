#!/usr/bin/env python3
"""scripts/release.py refuses a ShipLoop release that has no E2E round on record.

Each case runs the real script as a subprocess inside a disposable git
repository (its own HOME and git config, no network). A refusal and its fix go
through the same entry point: the fix is built from the names the refusal
prints, then the release command is run again and must accept it.
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/release.py"
LEARNINGS = "test/shiploop_e2e/LEARNINGS.md"
CARD = "---\nname: {leaf}\nversion: 1.0.0\n---\nA fixture skill.\n"


class ReleasePreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="release-preflight-")
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.repo = root / "repo"
        home = root / "home"
        home.mkdir()
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"),
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                        GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid")
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / "scripts").mkdir()
        shutil.copy(SCRIPT, self.repo / "scripts/release.py")
        for leaf in ("shiploop", "other"):
            self.write(f"skills/{leaf}/SKILL.md", CARD.format(leaf=leaf))
        self.write("catalog/plugins.json", json.dumps({
            "marketplace": {"name": "whichguy", "displayName": "Skill Craft", "description": "fixture",
                            "owner": {"name": "whichguy", "url": "https://github.com/whichguy"}},
            "geminiExtension": {"name": "skill-craft", "version": "1.0.0", "description": "fixture"},
            "plugins": [
                {"name": "shiploop", "displayName": "ShipLoop", "version": "1.0.0", "description": "fixture",
                 "icon": "catalog/assets/shiploop-icon.png", "featuredSkills": ["shiploop"],
                 "suggestedPrompts": ["Run ShipLoop"], "skills": ["shiploop"]},
                {"name": "skill-craft", "displayName": "Skill Craft", "version": "1.0.0", "description": "fixture",
                 "icon": "catalog/assets/skill-craft-icon.png", "featuredSkills": ["other"],
                 "suggestedPrompts": ["Run Other"], "skills": ["other"]},
            ],
            "internalSkills": [],
        }, indent=2) + "\n")
        self.write("plugins/shiploop/.gitkeep", "")
        self.write("plugins/skill-craft/.gitkeep", "")
        self.write("gemini-extension.json", json.dumps({"name": "skill-craft", "version": "1.0.0", "description": "fixture"}) + "\n")
        self.commit("base")

    # -- helpers

    def git(self, *args):
        result = subprocess.run(["git", "-C", str(self.repo), *args], env=self.env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def write(self, path, text):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self, subject, trailer=None):
        """Commit every written file, with an optional trailer in the final paragraph."""
        self.git("add", "-A")
        messages = ["-m", subject] + (["-m", trailer + "\nCo-Authored-By: Test <test@example.invalid>"] if trailer else [])
        self.git("commit", "-q", "--allow-empty", *messages)

    def release_commit(self):
        self.git("commit", "-q", "--allow-empty", "-m", "release: baseline", "-m",
                 "Skill-Craft-Release: plugin:shiploop@1.0.0, plugin:skill-craft@1.0.0, gemini@1.0.0, shiploop@1.0.0, other@1.0.0")

    def note(self, leaf, subject="feat: change", trailer=None):
        self.write(f"changes/{leaf}/n.md", "---\nbump: patch\n---\nA fixture change.\n")
        self.commit(subject, trailer)

    def release(self, *flags):
        return subprocess.run([sys.executable, "-B", "scripts/release.py", *flags], cwd=self.repo, env=self.env,
                              capture_output=True, text=True, timeout=60)

    def assertAccepted(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("release: shiploop 1.0.0 -> 1.0.1", result.stdout)

    def assertRefused(self, result):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("test/shiploop_e2e/LEARNINGS.md", result.stderr)
        self.assertIn("No-E2E-Round", result.stderr)
        return result.stderr

    def untouched(self):
        self.assertEqual(self.git("status", "--porcelain=v1", "--untracked-files=all"), "")
        self.assertTrue((self.repo / "changes/shiploop/n.md").is_file(), "the pending note must stay")

    # -- the rule

    def test_refused_with_no_learnings_commit_and_no_trailer(self):
        self.release_commit()
        self.note("shiploop")
        self.assertRefused(self.release("--dry-run"))

    def test_accepted_with_a_learnings_commit_after_the_change(self):
        self.release_commit()
        self.note("shiploop")
        self.write(LEARNINGS, "# Learnings\n\n## Run 1\n")
        self.commit("test(shiploop-e2e): run 1 and its learnings")
        self.assertAccepted(self.release("--dry-run"))

    def test_a_round_recorded_before_a_change_does_not_vouch_for_it(self):
        # 1.18.0 shipped three ShipLoop changes committed after the range's last LEARNINGS entry; the rule names them.
        self.release_commit()
        self.write(LEARNINGS, "# Learnings\n\n## Run 1\n")
        self.commit("test(shiploop-e2e): run 1 and its learnings")
        self.write("skills/shiploop/scripts/hook.py", "print('changed after the round')\n")
        self.commit("feat(shiploop): a change after the round")
        self.note("shiploop", subject="docs(shiploop): its note")
        message = self.assertRefused(self.release("--dry-run"))
        self.assertIn("2 change(s) committed after its latest E2E round", message)
        self.assertIn("feat(shiploop): a change after the round", message)
        self.assertIn("docs(shiploop): its note", message)
        self.git("commit", "-q", "--allow-empty", "-m", "chore: unrelated", "-m",
                 "No-E2E-Round: one trailer does not cover other commits\nCo-Authored-By: Test <test@example.invalid>")
        self.assertRefused(self.release("--dry-run"))
        self.write(LEARNINGS, "# Learnings\n\n## Run 1\n\n## Run 2\n")
        self.commit("test(shiploop-e2e): run 2 covers both")
        self.assertAccepted(self.release("--dry-run"))

    def test_accepted_with_a_trailer_that_has_a_reason(self):
        self.release_commit()
        self.note("shiploop", trailer="No-E2E-Round: docs-only release, no ShipLoop behaviour changed")
        self.assertAccepted(self.release("--dry-run"))

    def test_a_trailer_with_an_empty_reason_is_refused(self):
        self.release_commit()
        self.note("shiploop", trailer="No-E2E-Round:")
        self.assertRefused(self.release("--dry-run"))
        self.git("commit", "-q", "--amend", "-m", "feat: change", "-m", "No-E2E-Round:   \nCo-Authored-By: Test <test@example.invalid>")
        self.assertRefused(self.release("--dry-run"))

    def test_a_trailer_outside_the_final_paragraph_is_not_a_trailer(self):
        self.release_commit()
        self.write("changes/shiploop/n.md", "---\nbump: patch\n---\nA fixture change.\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "feat: change", "-m", "No-E2E-Round: written in the body\n\nand then more prose after it")
        self.assertRefused(self.release("--dry-run"))

    def test_a_learnings_commit_before_the_last_release_does_not_count(self):
        self.write(LEARNINGS, "# Learnings\n")
        self.commit("test(shiploop-e2e): an earlier run", "No-E2E-Round: an earlier release's reason")
        self.release_commit()
        self.note("shiploop")
        self.assertRefused(self.release("--dry-run"))

    def test_the_release_commit_itself_does_not_count(self):
        self.write(LEARNINGS, "# Learnings\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "release: baseline", "-m",
                 "Skill-Craft-Release: plugin:shiploop@1.0.0, plugin:skill-craft@1.0.0, gemini@1.0.0, shiploop@1.0.0, other@1.0.0")
        self.note("shiploop")
        self.assertRefused(self.release("--dry-run"))

    def test_only_the_named_file_counts(self):
        self.release_commit()
        self.write("docs/LEARNINGS.md", "# not the E2E journal\n")
        self.commit("docs: another learnings file")
        self.note("shiploop")
        self.assertRefused(self.release("--dry-run"))

    def test_a_learnings_commit_merged_from_a_branch_counts_when_the_branch_has_the_change(self):
        self.release_commit()
        self.note("shiploop")
        self.git("switch", "-q", "-c", "side")
        self.write(LEARNINGS, "# Learnings\n")
        self.commit("test(shiploop-e2e): a run on a side branch")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge side", "side")
        self.assertAccepted(self.release("--dry-run"))

    def test_a_side_branch_run_that_never_had_the_change_does_not_count(self):
        self.release_commit()
        self.git("switch", "-q", "-c", "side")
        self.write(LEARNINGS, "# Learnings\n")
        self.commit("test(shiploop-e2e): a run on a side branch")
        self.git("switch", "-q", "main")
        self.note("shiploop")
        self.git("merge", "-q", "--no-ff", "-m", "merge side", "side")
        self.assertRefused(self.release("--dry-run"))

    def old_branch_journal_after_release(self):
        """Merge a covered branch whose journal never contained the later main release."""
        self.env.update(GIT_AUTHOR_DATE="2020-01-02T00:00:00+0000",
                        GIT_COMMITTER_DATE="2020-01-02T00:00:00+0000")
        self.git("switch", "-q", "-c", "side")
        self.note("shiploop", subject="feat(shiploop): covered pending change")
        pending = self.git("rev-parse", "HEAD")
        self.env.update(GIT_AUTHOR_DATE="2020-01-03T00:00:00+0000",
                        GIT_COMMITTER_DATE="2020-01-03T00:00:00+0000")
        self.write(LEARNINGS, "# Learnings\n\n## Run covering the pending change\n")
        self.commit("test(shiploop-e2e): old branch round")
        journal = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "main")
        self.env.update(GIT_AUTHOR_DATE="2020-01-04T00:00:00+0000",
                        GIT_COMMITTER_DATE="2020-01-04T00:00:00+0000")
        self.write("skills/shiploop/SKILL.md", CARD.format(leaf="shiploop") + "Published content.\n")
        self.git("add", "skills/shiploop/SKILL.md")
        self.release_commit()
        published = self.git("rev-parse", "HEAD")
        self.assertIn("skills/shiploop/SKILL.md", self.git("diff-tree", "--no-commit-id", "--name-only", "-r", published))
        self.assertNotIn(published, self.git("rev-list", journal).splitlines())
        self.assertIn(pending, self.git("rev-list", journal).splitlines())
        self.env.update(GIT_AUTHOR_DATE="2020-01-05T00:00:00+0000",
                        GIT_COMMITTER_DATE="2020-01-05T00:00:00+0000")
        self.git("merge", "-q", "--no-ff", "-m", "merge covered old branch", "side")
        return published

    def test_old_branch_journal_does_not_reintroduce_the_published_release(self):
        self.old_branch_journal_after_release()
        self.assertAccepted(self.release("--dry-run"))
        self.untouched()

    def test_old_branch_journal_still_refuses_only_new_uncovered_changes(self):
        published = self.old_branch_journal_after_release()
        self.change("skills/shiploop/scripts/new.py", "feat(shiploop): genuinely new uncovered change")
        new = self.git("rev-parse", "--short", "HEAD")
        message = self.assertRefused(self.release("--dry-run"))
        self.assertIn("1 change(s) committed after its latest E2E round", message)
        self.assertEqual(re.findall(r"^  ([0-9a-f]+) (.+)$", message, re.MULTILINE),
                         [(new, "feat(shiploop): genuinely new uncovered change")])
        self.assertNotIn(published[:7], message)
        self.assertNotIn("release: baseline", message)
        self.untouched()

    def change(self, path, subject, trailer=None):
        """A ShipLoop change: write one file under the skill and commit it, with an optional trailer."""
        self.write(path, f"print({subject!r})\n")
        self.commit(subject, trailer)

    def test_a_merge_of_main_into_a_branch_that_both_changed_the_skill_is_not_a_change_of_its_own(self):
        # The repository merges main into branches (never rebases). A merge whose result differs from both parents in the
        # skill's paths is listed by `git log -- skills/shiploop/` although it adds nothing: 2.31.0 was refused twice for one.
        self.release_commit()
        self.git("switch", "-q", "-c", "side")
        self.change("skills/shiploop/scripts/side.py", "feat(shiploop): a change on the branch", "No-E2E-Round: covered on its own")
        self.git("switch", "-q", "main")
        self.change("skills/shiploop/scripts/main.py", "feat(shiploop): a change on main", "No-E2E-Round: covered on its own")
        self.git("switch", "-q", "side")
        self.git("merge", "-q", "--no-ff", "-m", "Merge main into side", "main")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--ff-only", "side")
        self.note("shiploop", trailer="No-E2E-Round: the note of a covered change")
        self.assertAccepted(self.release("--dry-run"))

    def test_a_change_a_merge_brings_in_is_still_named_and_the_merge_is_not(self):
        self.release_commit()
        self.git("switch", "-q", "-c", "side")
        self.change("skills/shiploop/scripts/side.py", "feat(shiploop): an uncovered change on the branch")
        self.git("switch", "-q", "main")
        self.change("skills/shiploop/scripts/main.py", "feat(shiploop): a covered change on main", "No-E2E-Round: covered on its own")
        self.git("merge", "-q", "--no-ff", "-m", "merge the side branch", "side")
        self.note("shiploop", trailer="No-E2E-Round: the note of a covered change")
        message = self.assertRefused(self.release("--dry-run"))
        self.assertIn("1 change(s)", message)
        self.assertIn("feat(shiploop): an uncovered change on the branch", message)
        self.assertNotIn("merge the side branch", message)
        self.assertNotIn("a covered change on main", message)
        self.write(LEARNINGS, "# Learnings\n\n## Run 1\n")
        self.commit("test(shiploop-e2e): a run after them")
        self.assertAccepted(self.release("--dry-run"))

    def test_what_a_conflict_resolution_itself_changed_is_not_read(self):
        # The one thing the rule no longer reads: the hand-written content of a merge that resolved a conflict. Both sides'
        # own commits are still read, so a side that was not covered would be named (the test above).
        self.release_commit()
        self.git("switch", "-q", "-c", "side")
        self.change("skills/shiploop/scripts/shared.py", "feat(shiploop): the side edits the shared file", "No-E2E-Round: covered on its own")
        self.git("switch", "-q", "main")
        self.change("skills/shiploop/scripts/shared.py", "feat(shiploop): main edits the shared file", "No-E2E-Round: covered on its own")
        conflicted = subprocess.run(["git", "-C", str(self.repo), "merge", "--no-ff", "--no-commit", "side"], env=self.env,
                                    capture_output=True, text=True, timeout=30)
        self.assertEqual(conflicted.returncode, 1, conflicted.stdout + conflicted.stderr)
        self.write("skills/shiploop/scripts/shared.py", "print('resolved by hand, differently from both sides')\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "Merge the side branch, resolving the conflict by hand")
        self.note("shiploop", trailer="No-E2E-Round: the note of a covered change")
        self.assertAccepted(self.release("--dry-run"))

    def test_a_release_that_does_not_ship_shiploop_is_not_asked(self):
        self.release_commit()
        self.note("other")
        result = self.release("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("release: other 1.0.0 -> 1.0.1", result.stdout)

    def test_an_output_only_release_is_not_asked(self):
        # No notes at all: the preflight has no ShipLoop release to gate.
        self.release_commit()
        result = self.release("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("No-E2E-Round", result.stdout + result.stderr)

    def test_the_first_release_looks_at_all_of_history(self):
        # No Skill-Craft-Release commit exists yet, so the range is every commit up to HEAD.
        self.note("shiploop")
        self.assertRefused(self.release("--dry-run"))
        self.write(LEARNINGS, "# Learnings\n")
        self.commit("test(shiploop-e2e): the first run")
        result = self.release("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("release: shiploop 1.0.0 -> 1.0.1", result.stdout)

    # -- dry run and real run

    def test_a_dry_run_shows_the_refusal_and_writes_nothing(self):
        self.release_commit()
        self.note("shiploop")
        head = self.git("rev-parse", "HEAD")
        self.assertRefused(self.release("--dry-run"))
        self.untouched()
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_an_accepted_dry_run_writes_nothing(self):
        self.release_commit()
        self.note("shiploop", trailer="No-E2E-Round: fixture")
        tree = self.git("rev-parse", "HEAD^{tree}")
        self.assertAccepted(self.release("--dry-run"))
        self.untouched()
        self.assertEqual(self.git("rev-parse", "HEAD^{tree}"), tree)

    def test_a_real_run_is_refused_before_it_writes_anything(self):
        self.release_commit()
        self.note("shiploop")
        head = self.git("rev-parse", "HEAD")
        self.assertRefused(self.release())
        self.untouched()
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    # -- the route: the refusal's named fixes, submitted through the same entry point

    def test_the_learnings_fix_the_refusal_names_clears_it(self):
        self.release_commit()
        self.note("shiploop")
        message = self.assertRefused(self.release("--dry-run"))
        named = re.search(r"\S*LEARNINGS\.md", message).group(0)
        self.write(named, "# Learnings\n\n## Run 7\n")
        self.commit("test(shiploop-e2e): run 7 and its learnings")
        self.assertAccepted(self.release("--dry-run"))

    def test_the_trailer_fix_the_refusal_names_clears_it(self):
        self.release_commit()
        self.note("shiploop")
        message = self.assertRefused(self.release("--dry-run"))
        key = re.search(r"'(No-E2E-Round): <reason>'", message).group(1)
        self.git("commit", "-q", "--amend", "-m", "feat: change", "-m", f"{key}: no live run for a prompt-only edit\nCo-Authored-By: Test <test@example.invalid>")
        self.assertAccepted(self.release("--dry-run"))

    def test_no_e2e_round_flag_allows_dry_run_and_writes_nothing(self):
        self.release_commit()
        self.note("shiploop")
        self.assertRefused(self.release("--dry-run"))
        self.assertAccepted(self.release("--dry-run", "--no-e2e-round", "owner approved"))
        self.untouched()

    def test_no_e2e_round_flag_requires_a_non_empty_reason(self):
        self.release_commit()
        self.note("shiploop")
        for empty in ("", "   "):
            result = self.release("--dry-run", "--no-e2e-round", empty)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("non-empty reason", result.stderr)
            self.untouched()

    def test_no_e2e_round_flag_records_trailer_on_the_release_commit(self):
        self.write("scripts/sync-plugin-views.sh", "#!/usr/bin/env bash\nexit 0\n")
        (self.repo / "scripts/sync-plugin-views.sh").chmod(0o755)
        self.commit("test: add stub sync script")
        self.release_commit()
        self.note("shiploop")
        result = self.release("--date", "2000-01-01", "--no-e2e-round", "owner waiver for prompt fix")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git("status", "--porcelain=v1", "--untracked-files=all"), "")
        self.assertIn("shiploop@1.0.1", self.git("log", "-1", "--format=%(trailers:key=Skill-Craft-Release,valueonly)"))
        self.assertEqual(
            self.git("log", "-1", "--format=%(trailers:key=No-E2E-Round,valueonly)"),
            "owner waiver for prompt fix",
        )


if __name__ == "__main__":
    unittest.main()
