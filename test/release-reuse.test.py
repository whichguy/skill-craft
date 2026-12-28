#!/usr/bin/env python3
"""Release reuse must fall back to the matrix when dispatch evidence is incomplete."""
import json
import os
import subprocess
import unittest
from unittest.mock import patch

from release_reuse import reusable_release

RELEASE_GROUPS = ["release-1", "release-2"]
REPO = "whichguy/skill-craft"
SHA = "9abcdef0" * 5
BRANCH = "release-candidate/" + SHA[:12]
URL = f"https://github.com/{REPO}/actions/runs/971"
TITLE = "CI workflow_dispatch release"
RUN = {
    "id": 971, "run_number": 20, "run_attempt": 1,
    "head_sha": SHA, "head_branch": BRANCH, "path": ".github/workflows/ci.yml",
    "repository": {"full_name": REPO}, "head_repository": {"full_name": REPO},
    "event": "workflow_dispatch", "display_title": TITLE, "html_url": URL,
    "status": "completed", "conclusion": "success",
}
JOBS = [
    {"id": i, "run_id": 971, "run_attempt": 1, "head_sha": SHA, "head_branch": BRANCH,
     "name": name, "status": "completed", "conclusion": conclusion}
    for i, (name, conclusion) in enumerate(
        [("plan", "success"), ("daily alert", "skipped")]
        + [(f"release / {group}", "success") for group in RELEASE_GROUPS],
        start=1,
    )
]


def response(key, items):
    return json.dumps({"total_count": len(items), key: items})


class ReleaseReuseTests(unittest.TestCase):
    def setUp(self):
        self.repo = patch.dict(os.environ, {"GITHUB_REPOSITORY": REPO})
        self.repo.start()
        self.addCleanup(self.repo.stop)

    def evaluate(self, runs=(RUN,), jobs=JOBS, final_runs=None):
        listing = response("workflow_runs", runs)
        with patch("release_reuse.subprocess.check_output", side_effect=[
            listing, response("jobs", jobs),
            listing if final_runs is None else response("workflow_runs", final_runs),
        ]) as command:
            return reusable_release(SHA, RELEASE_GROUPS), command.call_args_list

    def test_exact_release_ignores_newer_quick_dispatch(self):
        quick = dict(RUN, id=973, run_number=22, display_title="CI workflow_dispatch quick")
        older = dict(RUN, id=970, run_number=19, conclusion="failure")
        result, calls = self.evaluate([older, RUN, quick], list(reversed(JOBS)))
        self.assertEqual(result, URL)
        self.assertEqual(len(calls), 3)
        endpoints = [call.args[0][-1] for call in calls]
        self.assertEqual(endpoints, [
            f"repos/{REPO}/actions/workflows/ci.yml/runs?event=workflow_dispatch&head_sha={SHA}&per_page=100",
            f"repos/{REPO}/actions/runs/971/attempts/1/jobs?per_page=100",
            endpoints[0],
        ])
        self.assertTrue(all(call.kwargs["timeout"] <= 5 for call in calls))

    def test_wrong_release_identity_or_status(self):
        for changed in [
            {"head_sha": "a" * 40}, {"head_branch": "main"}, {"status": "in_progress"},
            {"conclusion": "failure"}, {"html_url": "https://example.org/runs/971"},
            {"run_attempt": 2}, {"run_attempt": True}, {"event": "push"},
            {"path": ".github/workflows/other.yml"}, {"display_title": "another workflow"},
            {"repository": {"full_name": "another/repo"}},
            {"head_repository": {"full_name": "another/repo"}}, {"head_repository": None},
        ]:
            with self.subTest(changed=changed):
                result, calls = self.evaluate([dict(RUN, **changed)])
                self.assertEqual(result, "")
                self.assertEqual(len(calls), 1)

    def test_superseding_or_ambiguous_dispatch(self):
        for changed in [
            {"conclusion": "failure"}, {"conclusion": None, "status": "in_progress"},
            {"head_branch": "main"}, {"run_number": RUN["run_number"]},
            {"display_title": "CI workflow_dispatch full", "conclusion": "failure"},
            {"display_title": "CI workflow_dispatch full", "conclusion": "success"},
        ]:
            with self.subTest(changed=changed):
                newer = {**RUN, "id": 972, "run_number": 21, **changed}
                self.assertEqual(self.evaluate([RUN, newer])[0], "")
                self.assertEqual(self.evaluate([RUN], final_runs=[RUN, newer])[0], "")
        self.assertEqual(self.evaluate([RUN], final_runs=[dict(RUN, run_attempt=2)])[0], "")

    def test_inexact_matrix_falls_back(self):
        for jobs in [
            JOBS[:-1], JOBS[1:], JOBS + JOBS[:1],
            JOBS + [dict(JOBS[-1], id=99, name="unrecognized")],
            [dict(JOBS[0], conclusion="skipped"), *JOBS[1:]],
            [JOBS[0], dict(JOBS[1], conclusion="success"), *JOBS[2:]],
            [*JOBS[:-1], dict(JOBS[-1], conclusion="failure")],
            [*JOBS[:-1], dict(JOBS[-1], status="in_progress")],
            [*JOBS[:-1], dict(JOBS[-1], run_attempt=2)],
            [*JOBS[:-1], dict(JOBS[-1], run_id=999)],
            [*JOBS[:-1], dict(JOBS[-1], head_sha="a" * 40)],
            [*JOBS[:-1], dict(JOBS[-1], head_branch="main")],
        ]:
            with self.subTest(jobs=jobs):
                self.assertEqual(self.evaluate(jobs=jobs)[0], "")

    def test_unavailable_or_malformed_api_response_falls_back(self):
        listing = response("workflow_runs", [RUN])
        jobs = response("jobs", JOBS)
        for replies in [
            [subprocess.CalledProcessError(1, "gh")],
            [FileNotFoundError("gh")],
            [listing, subprocess.TimeoutExpired("gh", 5)],
            [listing, jobs, subprocess.TimeoutExpired("gh", 5)],
            ["not JSON"], ["[]"], ["null"],
            [json.dumps({"total_count": 2, "workflow_runs": [RUN]})],
            [listing, json.dumps({"total_count": len(JOBS) + 1, "jobs": JOBS})],
            [listing, response("jobs", [None])],
        ]:
            with self.subTest(replies=replies):
                with patch("release_reuse.subprocess.check_output", side_effect=replies):
                    self.assertEqual(reusable_release(SHA, RELEASE_GROUPS), "")

    def test_missing_or_invalid_inputs_fall_back_without_api(self):
        with patch("release_reuse.subprocess.check_output") as command:
            self.assertEqual(reusable_release(SHA[:12], RELEASE_GROUPS), "")
            self.assertEqual(reusable_release(SHA, ["wrong"]), "")
            self.assertEqual(reusable_release(SHA, [RELEASE_GROUPS[0]] * 2), "")
            self.assertEqual(reusable_release(SHA, []), "")
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": ""}):
                self.assertEqual(reusable_release(SHA, RELEASE_GROUPS), "")
            command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
