"""Read-only verification of the release dispatch that may cover a main push."""
import json
import os
import re
import subprocess

_RELEASE = "CI workflow_dispatch release"
_FULL = "CI workflow_dispatch full"
_QUICK = "CI workflow_dispatch quick"


def _api_items(endpoint, key):
    result = subprocess.check_output(
        ["gh", "api", "--hostname", "github.com", endpoint],
        text=True,
        stderr=subprocess.DEVNULL,
        timeout=5,
    )
    data = json.loads(result)
    items = data[key]
    count = data["total_count"]
    if type(count) is not int or not isinstance(items, list) or count != len(items):
        raise ValueError("incomplete GitHub response")
    return items


def _newest_dispatch(endpoint, repo, sha):
    runs = _api_items(endpoint, "workflow_runs")
    numbers = set()
    ids = set()
    candidates = []
    for run in runs:
        number = run["run_number"]
        run_id = run["id"]
        title = run["display_title"]
        if (type(number) is not int or number < 1 or number in numbers
                or type(run_id) is not int or run_id < 1 or run_id in ids
                or run["repository"]["full_name"] != repo
                or run["head_sha"] != sha or run["event"] != "workflow_dispatch"
                or run["path"] != ".github/workflows/ci.yml"
                or title not in (_RELEASE, _FULL, _QUICK)):
            raise ValueError("ambiguous GitHub dispatch history")
        numbers.add(number)
        ids.add(run_id)
        if title in (_RELEASE, _FULL):
            candidates.append(run)
    return max(candidates, key=lambda run: run["run_number"], default={})


def _matching_jobs(endpoint, expected, run_id, sha, branch):
    jobs = _api_items(endpoint, "jobs")
    actual = {}
    ids = set()
    for job in jobs:
        name = job["name"]
        job_id = job["id"]
        if (name not in expected or name in actual
                or type(job_id) is not int or job_id < 1 or job_id in ids
                or type(job["run_id"]) is not int or job["run_id"] != run_id
                or type(job["run_attempt"]) is not int or job["run_attempt"] != 1
                or job["head_sha"] != sha or job["head_branch"] != branch
                or job["status"] != "completed"):
            return False
        actual[name] = job["conclusion"]
        ids.add(job_id)
    return actual == expected


def reusable_release(sha, groups):
    """Return the canonical run URL only when the release matrix is verified."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    try:
        if (not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", repo)
                or not re.fullmatch(r"[0-9a-f]{40}", sha)):
            return ""
        expected = {f"release / {group}": "success" for group in groups}
        if (not expected or len(expected) != len(groups)
                or any(not re.fullmatch(r"release-[1-9][0-9]*", group) for group in groups)):
            return ""
        expected.update({"plan": "success", "daily alert": "skipped"})

        branch = f"release-candidate/{sha[:12]}"
        actions = f"repos/{repo}/actions"
        runs = f"{actions}/workflows/ci.yml/runs?event=workflow_dispatch&head_sha={sha}&per_page=100"
        run = _newest_dispatch(runs, repo, sha)
        if not run:
            return ""
        run_id = run["id"]
        url = f"https://github.com/{repo}/actions/runs/{run_id}"
        if (run["display_title"] != _RELEASE or run["head_branch"] != branch
                or run["head_repository"]["full_name"] != repo
                or type(run["run_attempt"]) is not int or run["run_attempt"] != 1
                or run["status"] != "completed" or run["conclusion"] != "success"
                or run["html_url"] != url):
            return ""
        if not _matching_jobs(f"{actions}/runs/{run_id}/attempts/1/jobs?per_page=100",
                              expected, run_id, sha, branch):
            return ""
        # A newer dispatch or a rerun may have appeared while polling the jobs.
        return url if _newest_dispatch(runs, repo, sha) == run else ""
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        return ""
