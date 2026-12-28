#!/usr/bin/env python3
"""CI tier selection (quick for ordinary changes, release for releases, full daily) and exact-checkout guards."""
import argparse
import json
import os
import re
from pathlib import Path, PurePosixPath
import subprocess

import suite_catalog

# Four disjoint groups cover the full catalog once on CI's latest stable Python.
FULL_GROUPS = ["core", "shiploop-1", "shiploop-2", "shiploop-3"]
# Ordinary quick and full runs get a separate early warning job.
EARLY_GROUPS = ["fast"]
# A release runs every suite but the long ones, which wait for the daily full run (suite_catalog.release).
RELEASE_GROUPS = list(suite_catalog.RELEASE_GROUPS)


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root).decode("utf-8", "surrogateescape").strip()


RELEASE_TRAILER = "Skill-Craft-Release:"
ZERO_SHA = "0" * 40


def commit_exists(root, rev):
    if not isinstance(rev, str) or not rev or rev == ZERO_SHA or rev.startswith("-"):
        return False
    return subprocess.run(["git", "cat-file", "-e", f"{rev}^{{commit}}"], cwd=root,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def is_release(root, rev="HEAD"):
    """A release commit (scripts/release.py) carries the Skill-Craft-Release trailer."""
    body = git(root, "log", "-1", "--format=%B", rev)
    return any(line.startswith(RELEASE_TRAILER) for line in body.splitlines())


def pushes_release(root, before):
    """Whether any commit in a verified before..HEAD range is a release commit.

    scripts/release.py never pushes, so a release commit can reach main under
    a later ordinary commit; it still needs the release tier.
    """
    if not ancestor(root, before):
        raise ValueError("release detection requires a verified ancestor base")
    revs = git(root, "rev-list", f"{before}..HEAD").split()
    return any(is_release(root, rev) for rev in revs)


def parent(root):
    return git(root, "rev-parse", "HEAD^1") if commit_exists(root, "HEAD^1") else ""


# Exact infrastructure paths only: ordinary runtime/protocol/state edits remain targeted.
INFRASTRUCTURE_PATHS = frozenset({
    "test/release_reuse.py", "test/release-reuse.test.py",
    ".github/workflows/ci.yml", "test/ci_policy.py", "test/ci-policy.test.py",
    "test/suite_catalog.py", "test/test-groups.test.py", "test/run_suites.py",
    "test/run-all.sh", "test/suite_durations.json", "test/ci_summary.py",
    "test/ci-summary.test.py", "test/ci_node_stable.cjs",
})


def ancestor(root, base, head="HEAD"):
    return commit_exists(root, base) and subprocess.run(
        ["git", "merge-base", "--is-ancestor", base, head], cwd=root,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


TRIVIAL_FILES = frozenset({"LICENSE", ".gitignore", ".gitattributes"})
NON_TRIVIAL_PREFIXES = (
    "skills/", "agents/", "changes/", "scripts/", "test/", "catalog/", "plugins/",
    ".github/", ".claude-plugin/", ".antigravity-plugin/", ".grok-plugin/", ".cursor-plugin/", ".agents/",
)


def is_trivial_docs(changed):
    """True when every changed file is unreferenced prose or non-runtime repository metadata."""
    paths = [p for p in changed if p]
    if not paths:
        return False
    if any(not (p.endswith(".md") or p in TRIVIAL_FILES) or p.startswith(NON_TRIVIAL_PREFIXES) for p in paths):
        return False
    return not suite_catalog.targeted(paths)


def known_changes(root, base, reason):
    if not base or not ancestor(root, base):
        return "full", "change base unknown or not an ancestor; safe full run", ""
    try:
        changed = git(root, "diff", "--no-renames", "--name-only", base, "HEAD").splitlines()
    except subprocess.CalledProcessError:
        return "full", "change range unavailable; safe full run", ""
    if INFRASTRUCTURE_PATHS.intersection(changed):
        return "full", "CI selection/runner/catalog infrastructure changes", ""
    hubs = suite_catalog.hub_paths(changed)
    if hubs:
        return "full", f"high-fanout shared core/hub changes ({', '.join(hubs[:3])})", ""
    if is_trivial_docs(changed):
        return "trivial", "documentation/prose changes only (verified by preflight)", base
    return "quick", reason, base


def select(root, event_name, event, requested):
    """Select full whenever the complete change range cannot be established."""
    if event_name == "workflow_dispatch":
        if requested not in {"quick", "release", "full"}:
            raise ValueError("manual CI requires an explicit quick, release or full tier")
        if requested != "quick":
            return requested, "explicit manual selection", ""
        return known_changes(root, parent(root), "explicit manual selection")
    if event_name == "schedule":
        return "full", "scheduled daily full run", ""
    if event_name == "pull_request":
        try:
            pr = event["pull_request"]
            refs = [pr["base"]["sha"], pr["head"]["sha"]]
            if not all(isinstance(ref, str) and re.fullmatch(r"[0-9a-fA-F]{40}", ref)
                       and commit_exists(root, ref) for ref in refs):
                return "full", "pull request base unknown; safe full run", ""
            base = git(root, "merge-base", *refs)
        except (KeyError, TypeError, subprocess.CalledProcessError):
            return "full", "pull request base unknown; safe full run", ""
        return known_changes(root, base, "pull request changes")
    if event_name == "push":
        before = event.get("before", "") if isinstance(event, dict) else ""
        if (not isinstance(before, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", before)
                or not ancestor(root, before)):
            return "full", "push base unknown or not an ancestor; safe full run", ""
        tier, reason, base = known_changes(root, before, "pushed changes")
        # A push that also edits CI infrastructure or a hub still runs full.
        if tier != "full" and pushes_release(root, before):
            # Never test less than an ordinary push of the same edits would: source commits bundled with the
            # release can select long suites. plugins/ is generated from that source, so it selects nothing itself.
            changed = [p for p in git(root, "diff", "--no-renames", "--name-only", before, "HEAD").splitlines()
                       if not p.startswith("plugins/")]
            if suite_catalog._NIGHTLY_IDS & {suite.id for suite in suite_catalog.quick(changed)}:
                return "full", "release commit pushed with edits that select long suites", ""
            return "release", "release commit", ""
        return tier, reason, base
    return "full", "unclassified event; safe full run", ""


def boundary_base(root, event_name, event, expected):
    """Validate history independently of the planner; never narrow a push range."""
    if git(root, "rev-parse", "HEAD") != expected:
        raise ValueError("release boundary checkout does not match candidate SHA")
    if event_name in {"workflow_dispatch", "schedule"}:
        return None
    if event_name == "pull_request":
        pr = event["pull_request"]
        parents = git(root, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
        if len(parents) != 2 or parents != [pr["base"]["sha"], pr["head"]["sha"]]:
            raise ValueError("release boundary requires the PR merge candidate and validated first parent")
        return parents[0]
    if event_name != "push":
        raise ValueError("release boundary: unsupported event " + event_name)
    if not isinstance(event, dict):
        raise ValueError("release boundary: invalid push event; full history required")
    base = event.get("before", "")
    if (not isinstance(base, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", base)
            or base == ZERO_SHA or not ancestor(root, base)):
        raise ValueError("release boundary: push base absent, invalid, missing or not an ancestor; full history required")
    return base


def boundary(root, event_name, event, expected):
    base = boundary_base(root, event_name, event, expected)
    if base is None:
        print("release boundary: not applicable for " + event_name)
        return
    subprocess.run(["python3", "-B", "scripts/check-release-boundary.py", "--base", base],
                   cwd=root, check=True)


def guard(root, expected):
    actual = git(root, "rev-parse", "HEAD")
    if actual != expected:
        raise ValueError(f"checkout identity changed: expected {expected}, got {actual}")
    subprocess.run(["git", "diff", "--exit-code"], cwd=root, check=True)
    subprocess.run(["git", "diff", "--cached", "--exit-code"], cwd=root, check=True)
    paths = []
    for flags in (("--exclude-standard",), ("--ignored", "--exclude-standard")):
        raw = subprocess.check_output(["git", "ls-files", "--others", "-z", *flags], cwd=root)
        paths.extend(p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p)
    unexpected = [p for p in paths if not (
        "__pycache__" in PurePosixPath(p).parts and p.endswith(".pyc")
        and not (Path(root) / p).is_symlink()
    )]
    if unexpected:
        raise ValueError("unexpected checkout outputs: " + repr(unexpected))
    print(f"Checkout unchanged: {actual}")


ALERT_TITLE = "Daily full run is red"


def alert(sha, plan, checks, run_url, gh="gh", owner=""):
    """Keep one issue open for as long as the daily full run is red; return what was done.

    A release does not run the long suites, so a red daily run has to reach someone. The repository is public:
    the issue holds only the run link, the commit and the two job results.
    """
    def call(*args):
        return subprocess.check_output([gh, *args], text=True)

    listed = json.loads(call("issue", "list", "--state", "open", "--limit", "200", "--json", "number,title"))
    number = next((str(issue["number"]) for issue in listed if issue["title"] == ALERT_TITLE), None)
    if plan == checks == "success":
        if number is None:
            return "green"
        call("issue", "close", number, "--comment", f"A daily run passed at {sha}: {run_url}")
        return "closed"
    body = (f"The daily full run did not pass at {sha} (plan: {plan}, test jobs: {checks}): {run_url}\n\n"
            "Fix it before new work (AGENTS.md, Testing). This closes itself when a daily run passes.")
    if number is None:
        # A bot's issue reaches only watchers; a mention notifies the owner either way.
        if owner:
            body += f"\n\ncc @{owner}"
        call("issue", "create", "--title", ALERT_TITLE, "--body", body)
        return "opened"
    call("issue", "comment", number, "--body", body)
    return "commented"


def prompt_card(text, leaf):
    """Accept only the repository's canonical, unambiguous frontmatter."""
    if not text.startswith("---\n"):
        return False
    header, end, _ = text[4:].partition("\n---\n")
    if not end or not re.search(rf"^name: {re.escape(leaf)}$", header, re.M):
        return False
    keys = re.findall(r"^[ \t]*(name|metadata|skill_craft|kind)[ \t]*:", header, re.M)
    return (keys == ["name", "metadata", "skill_craft", "kind"]
            and bool(re.search(r"^metadata:\n(?:  short-description: .+\n)?"
                               r"  skill_craft:\n    kind: prompt-only$", header, re.M)))


def card_only(root, base, changed):
    """Narrow only an existing prompt card and optional flat notes for that leaf."""
    cards = [p for p in changed if re.fullmatch(r"skills/[a-z0-9-]+/SKILL[.]md", p)]
    if len(cards) != 1:
        return False
    card = cards[0]
    leaf = card.split("/")[1]
    if any(p != card and not re.fullmatch(rf"changes/{leaf}/[\w.-]+[.]md", p) for p in changed):
        return False
    for rev in (base, "HEAD"):
        entries = git(root, "ls-tree", rev, "--", *changed).splitlines()
        if any(not entry.startswith("100644 blob ") for entry in entries):
            return False
        if not any(entry.endswith("\t" + card) for entry in entries):
            return False
        if not prompt_card(git(root, "show", f"{rev}:{card}"), leaf):
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "guard", "boundary", "alert"))
    parser.add_argument("--expected-sha", required=True)
    args = parser.parse_args()
    root = Path.cwd()
    try:
        if args.command == "alert":
            done = alert(args.expected_sha, os.environ["PLAN_RESULT"], os.environ["CHECKS_RESULT"],
                         os.environ["RUN_URL"], os.environ.get("GH_BIN", "gh"),
                         os.environ.get("GITHUB_REPOSITORY_OWNER", ""))
            print("daily alert: " + done)
            return 0
        if args.command == "guard":
            guard(root, args.expected_sha)
            return 0
        source = git(root, "rev-parse", "HEAD")
        if source != args.expected_sha:
            raise ValueError("checkout does not match the event's candidate SHA")
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        if args.command == "boundary":
            boundary(root, os.environ["GITHUB_EVENT_NAME"], event, args.expected_sha)
            return 0
        tier, reason, base = select(root, os.environ["GITHUB_EVENT_NAME"], event, os.environ.get("REQUESTED_TIER", ""))
        from run_suites import changed_paths
        from suite_catalog import planned_quick_groups
        changed = changed_paths(root, base) if base else ()
        if tier == "trivial":
            groups = []
        elif tier == "full":
            groups = EARLY_GROUPS + FULL_GROUPS
        elif tier == "release":
            groups = RELEASE_GROUPS
            if os.environ["GITHUB_EVENT_NAME"] == "push" and event.get("ref") == "refs/heads/main":
                from release_reuse import reusable_release
                proof = reusable_release(source, groups)
                if proof:
                    tier, groups, reason = "reused", [], f"Release matrix already passed on this commit: {proof}"
        elif tier == "quick" and card_only(root, base, changed):
            groups = ["card"]
            reason = "One prompt-only skill card and its direct checks"
        else:
            # The short suites run on every push too: a stale test elsewhere turns red in minutes, not at release.
            groups = EARLY_GROUPS + list(planned_quick_groups(changed))
        result = {"tier": tier, "groups": groups, "source_sha": source, "base": base, "reason": reason}
        print(json.dumps(result, indent=2))
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            for key in ("tier", "source_sha", "base"):
                output.write(f"{key}={result[key]}\n")
            output.write("groups=" + json.dumps(groups) + "\n")
        from ci_summary import selection_counts
        counts = selection_counts(groups, changed, change_scope_available=bool(base))
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            summary.write(f"### CI {tier}\n\n{reason}.\n\nCandidate: `{source}`\n\n"
                          f"Groups: {', '.join(groups)}\n\nSelection scopes: {json.dumps(counts, sort_keys=True)}\n" + (f"\nChanges since: `{base}`\n" if base else ""))
        return 0
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"ci-policy: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
