#!/usr/bin/env python3
"""Keep release output out of ordinary commits.

Only a release commit (made by scripts/release.py, marked with a
`Skill-Craft-Release:` trailer) may change release output:

  - plugins/**, the host catalogs, gemini-extension.json, and the README inventory block
  - the `version:` field of any skills/<leaf>/SKILL.md
  - plugin or geminiExtension `version` fields in catalog/plugins.json
  - the version in catalog/shiploop-hooks.json (after its initial 1.0.0 seed)
  - the version in catalog/question-cards-ui.json (after its initial 1.0.0 seed)
  - CHANGELOG.md

A release commit is checked out in a temporary worktree and its output must
match its own source (`sync-plugin-views.sh --check`).

Ordinary commits change source and add a note under changes/<leaf>/ for every
skill whose skills/<leaf>/ tree or agents/<leaf>.md card they change. A commit
may opt itself out with a `No-Change-Note: <reason>` trailer. Only scripts/release.py
may delete a note that was pending before the range.

Usage:
  check-release-boundary.py --base REV [--head REV]
"""

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = "scripts/check-release-boundary.py"
RELEASE_TRAILER = "Skill-Craft-Release"
NO_NOTE_TRAILER = "No-Change-Note"
GENERATED_PREFIXES = ("plugins/", ".antigravity-plugin/", ".grok-plugin/", ".cursor-plugin/", ".claude-plugin/", ".agents/plugins/")
GENERATED_FILES = ("CHANGELOG.md", "gemini-extension.json")
INVENTORY = re.compile(r"<!-- skill-craft:inventory:start -->.*?<!-- skill-craft:inventory:end -->", re.S)
VERSION = re.compile(r"\A---\n(?:(?!---\n).*\n)*?version:[ \t]*(\S.*?)[ \t]*\n(?:.*\n)*?---\n")
SKILL_CARD = re.compile(r"^skills/([^/]+)/SKILL\.md$")
CATALOG = "catalog/plugins.json"
HOOK_CATALOG = "catalog/shiploop-hooks.json"
HOOK_PACKAGE = "plugins/shiploop-hooks"
HOOK_MANIFEST = f"{HOOK_PACKAGE}/.codex-plugin/plugin.json"
QC_UI_CATALOG = "catalog/question-cards-ui.json"
QC_UI_PACKAGE = "plugins/question-cards-ui"
QC_UI_MANIFEST = f"{QC_UI_PACKAGE}/.antigravity-plugin/plugin.json"
LEGACY_BUNDLE = "catalog/skill-craft-plugin.json"
LEAF_SOURCE = re.compile(r"^(?:skills/([^/]+)/|agents/([^/]+)\.md$)")
NOTE = re.compile(r"^changes/([^/]+)/[^/]+\.md$")
TRAILER_LINE = re.compile(rf"^({RELEASE_TRAILER}|{NO_NOTE_TRAILER})\s*:", re.I | re.M)


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def show(rev, path, *, text=True):
    result = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}:{path}"], capture_output=True, text=text)
    return result.stdout if result.returncode == 0 else None


def exists(rev, path):
    return subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{rev}:{path}"],
                          capture_output=True).returncode == 0


def trailers(rev):
    found = {}
    for line in git("log", "-1", "--format=%(trailers:only,unfold)", rev).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            found.setdefault(key.strip().lower(), []).append(value.strip())
    return found


def misplaced(rev, tags):
    keys = sorted({m.group(1) for m in TRAILER_LINE.finditer(git("log", "-1", "--format=%B", rev))
                   if m.group(1).lower() not in tags})
    if not keys:
        return ""
    return (f" ({', '.join(keys)} is in the message but git does not read it as a trailer. Put it in the "
            "final paragraph with Co-Authored-By and no blank line between them.)")


def card_version(text):
    if text is None:
        return None
    match = VERSION.match(text)
    return match.group(1) if match else None


def bundle_version(text):
    try:
        return json.loads(text).get("version") if text is not None else None
    except (ValueError, AttributeError):
        return "<unreadable>"


def catalog_versions(text):
    """Return dict of plugin/gemini versions from catalog/plugins.json, or None/'<unreadable>'."""
    if text is None:
        return None
    try:
        data = json.loads(text)
    except (ValueError, AttributeError):
        return "<unreadable>"
    if not isinstance(data, dict):
        return "<unreadable>"
    versions = {}
    for p in data.get("plugins") or []:
        if not isinstance(p, dict) or not p.get("name"):
            return "<unreadable>"
        versions[p["name"]] = p.get("version")
    gem = data.get("geminiExtension")
    if isinstance(gem, dict) and "version" in gem:
        versions["__gemini__"] = gem.get("version")
    return versions


def inventory(text):
    if text is None:
        return None
    match = INVENTORY.search(text)
    return match.group(0) if match else None


def release_output_changes(rev):
    """Release-output paths a single commit changes, compared with its first parent."""
    parent = f"{rev}^"
    changed = git("diff", "--name-only", "--no-renames", parent, rev).split()
    found = []
    for path in changed:
        if path.startswith(GENERATED_PREFIXES) or path in GENERATED_FILES:
            found.append(path)
        elif path == "README.md" and inventory(show(parent, path)) != inventory(show(rev, path)):
            found.append("README.md (inventory block)")
        elif path == CATALOG:
            old_cat = catalog_versions(show(parent, CATALOG))
            new_cat = catalog_versions(show(rev, CATALOG))
            if new_cat == "<unreadable>":
                found.append(f"{path} (version)")
            elif old_cat is not None:
                if old_cat != new_cat:
                    found.append(f"{path} (version)")
            else:
                # Transition from legacy catalog/skill-craft-plugin.json -> catalog/plugins.json:
                # allow only if skill-craft keeps its parent version.
                legacy_ver = bundle_version(show(parent, LEGACY_BUNDLE))
                if legacy_ver is not None and isinstance(new_cat, dict) and new_cat.get("skill-craft") != legacy_ver:
                    found.append(f"{path} (version)")
        elif path == LEGACY_BUNDLE and bundle_version(show(parent, path)) != bundle_version(show(rev, path)):
            if show(parent, path) is not None and show(rev, path) is not None:
                found.append(f"{path} (version)")
        elif path in (HOOK_CATALOG, QC_UI_CATALOG):
            before = show(parent, path)
            after = show(rev, path)
            if before is None:
                try:
                    if json.loads(after) != {"version": "1.0.0"}:
                        found.append(f"{path} (version)")
                except (TypeError, ValueError):
                    found.append(f"{path} (version)")
            elif after != before:
                found.append(f"{path} (version)")
        elif SKILL_CARD.match(path) and card_version(show(parent, path)) != card_version(show(rev, path)):
            if show(parent, path) is not None and show(rev, path) is not None:
                found.append(f"{path} (version)")
    return changed, found


def predates_guard(rev):
    return not any(exists(parent, GUARD) for parent in git("log", "-1", "--format=%P", rev).split())


def output_matches_source(rev):
    temp = Path(tempfile.mkdtemp(prefix="release-boundary-"))
    tree = temp / "tree"
    try:
        git("worktree", "add", "-q", "--detach", str(tree), rev)
        result = subprocess.run(["bash", "scripts/sync-plugin-views.sh", "--check"], cwd=tree,
                                capture_output=True, text=True)
        if result.returncode != 0:
            sys.stderr.write(result.stdout + result.stderr)
        return result.returncode == 0
    finally:
        subprocess.run(["git", "-C", str(ROOT), "worktree", "remove", "--force", str(tree)], capture_output=True)
        shutil.rmtree(temp, ignore_errors=True)


def hook_manifest_without_version(manifest, version):
    value = re.escape(version.encode("ascii"))
    pattern = rb'("version"\s*:\s*")' + value + rb'(?=")'
    without_version, matches = re.subn(pattern, rb"\g<1>", manifest)
    if matches != 1:
        raise ValueError("expected one literal version in the generated manifest")
    return without_version


def hook_release_problem(rev, release_trailers):
    """Require a new Codex cache version exactly when the companion payload changes."""
    parent = f"{rev}^"
    catalog = show(rev, HOOK_CATALOG)
    manifest = show(rev, HOOK_MANIFEST, text=False)
    previous_manifest = show(parent, HOOK_MANIFEST, text=False)
    if catalog is None and manifest is None and previous_manifest is None:
        return None
    if catalog is None or manifest is None:
        return "release must include the shiploop-hooks catalog and generated package"
    try:
        version = json.loads(manifest)["version"]
        if json.loads(catalog) != {"version": version}:
            return "shiploop-hooks catalog version does not match its generated manifest"
        payload_changed = True
        if previous_manifest is not None:
            previous_version = json.loads(previous_manifest)["version"]
            major, minor, patch = map(int, previous_version.split("."))
            manifest_mode_changed = bool(git("diff", "--summary", "--no-renames", parent, rev, "--", HOOK_MANIFEST))
            manifest_changed = (hook_manifest_without_version(previous_manifest, previous_version)
                                != hook_manifest_without_version(manifest, version))
            payload_changed = manifest_changed or manifest_mode_changed or bool(git(
                "diff", "--name-only", "--no-renames", parent, rev, "--", HOOK_PACKAGE, f":(exclude){HOOK_MANIFEST}"
            ))
            expected = f"{major}.{minor}.{patch + 1}" if payload_changed else previous_version
        else:
            expected = "1.0.0"
        if version != expected:
            return f"shiploop-hooks payload requires version {expected}, got {version}"
        tokens = set(re.split(r"[,\s]+", " ".join(release_trailers)))
        hook_tokens = {token for token in tokens if token.startswith("plugin:shiploop-hooks@")}
        if hook_tokens != ({f"plugin:shiploop-hooks@{version}"} if payload_changed else set()):
            return "shiploop-hooks release trailer must match its payload and version"
        if payload_changed:
            old_main = catalog_versions(show(parent, CATALOG)).get("shiploop")
            new_main = catalog_versions(show(rev, CATALOG)).get("shiploop")
            if not new_main or new_main == old_main or f"plugin:shiploop@{new_main}" not in tokens:
                return "shiploop must release a new version with a changed shiploop-hooks payload"
    except (AttributeError, TypeError, ValueError, KeyError) as exc:
        return f"invalid shiploop-hooks release metadata: {exc}"
    return None


def qc_ui_release_problem(rev, release_trailers):
    """Require a new Antigravity companion version exactly when its payload changes."""
    parent = f"{rev}^"
    catalog = show(rev, QC_UI_CATALOG)
    manifest = show(rev, QC_UI_MANIFEST, text=False)
    previous_manifest = show(parent, QC_UI_MANIFEST, text=False)
    if catalog is None and manifest is None and previous_manifest is None:
        return None
    if catalog is None or manifest is None:
        return "release must include the question-cards-ui catalog and generated package"
    try:
        version = json.loads(manifest)["version"]
        if json.loads(catalog) != {"version": version}:
            return "question-cards-ui catalog version does not match its generated manifest"
        payload_changed = True
        if previous_manifest is not None:
            previous_version = json.loads(previous_manifest)["version"]
            major, minor, patch = map(int, previous_version.split("."))
            manifest_mode_changed = bool(git("diff", "--summary", "--no-renames", parent, rev, "--", QC_UI_MANIFEST))
            manifest_changed = (hook_manifest_without_version(previous_manifest, previous_version)
                                != hook_manifest_without_version(manifest, version))
            payload_changed = manifest_changed or manifest_mode_changed or bool(git(
                "diff", "--name-only", "--no-renames", parent, rev, "--", QC_UI_PACKAGE, f":(exclude){QC_UI_MANIFEST}"
            ))
            expected = f"{major}.{minor}.{patch + 1}" if payload_changed else previous_version
        else:
            expected = "1.0.0"
        if version != expected:
            return f"question-cards-ui payload requires version {expected}, got {version}"
        tokens = set(re.split(r"[,\s]+", " ".join(release_trailers)))
        qc_tokens = {token for token in tokens if token.startswith("plugin:question-cards-ui@")}
        if qc_tokens != ({f"plugin:question-cards-ui@{version}"} if payload_changed else set()):
            return "question-cards-ui release trailer must match its payload and version"
    except (AttributeError, TypeError, ValueError, KeyError) as exc:
        return f"invalid question-cards-ui release metadata: {exc}"
    return None


def note_changes(rev):
    rows = git("diff", "--name-status", "--no-renames", f"{rev}^", rev, "--", "changes").splitlines()
    return [tuple(row.split("\t", 1)) for row in rows if row]


def pending_notes_problem():
    spec = importlib.util.spec_from_file_location("skill_craft_release", ROOT / "scripts/release.py")
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)
    try:
        release.plan()
    except release.ReleaseError as exc:
        return f"pending change notes would break the next release: {exc}"
    return None


def check_range(base, head):
    if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{base}^{{commit}}"],
                      capture_output=True).returncode != 0:
        raise SystemExit(f"release boundary: base {base} is not a commit in this clone "
                         "(force push or shallow fetch?); pass a reachable --base")
    problems = []
    touched = {}
    noted_paths = set()
    for rev in git("rev-list", "--no-merges", "--reverse", f"{base}..{head}").split():
        subject = git("log", "-1", "--format=%h %s", rev).strip()
        if predates_guard(rev):
            print(f"check-release-boundary: skip {subject.split()[0]} (predates the release guard)")
            continue
        tags = trailers(rev)
        if RELEASE_TRAILER.lower() in tags:
            if not output_matches_source(rev):
                problems.append(f"{subject}: release commit output does not match its source")
            problem = hook_release_problem(rev, tags[RELEASE_TRAILER.lower()])
            if problem:
                problems.append(f"{subject}: {problem}")
            qc_problem = qc_ui_release_problem(rev, tags[RELEASE_TRAILER.lower()])
            if qc_problem:
                problems.append(f"{subject}: {qc_problem}")
            continue
        hint = misplaced(rev, tags)
        changed, output = release_output_changes(rev)
        if output:
            problems.append(f"{subject}: changes release output without a {RELEASE_TRAILER} trailer: "
                            + ", ".join(output[:5]) + (" …" if len(output) > 5 else "") + hint)
        for status, path in note_changes(rev):
            if not NOTE.match(path):
                continue
            if status in ("A", "M"):
                noted_paths.add(path)
            elif status == "D" and path in noted_paths:
                noted_paths.discard(path)
            elif status == "D" and exists(base, path):
                problems.append(f"{subject}: deletes pending change note {path}; "
                                "only scripts/release.py consumes notes")
        if NO_NOTE_TRAILER.lower() in tags:
            continue
        for path in changed:
            source = LEAF_SOURCE.match(path)
            if source:
                touched.setdefault(source.group(1) or source.group(2), []).append((subject, path, hint))
    noted = {NOTE.match(path).group(1) for path in noted_paths}
    for leaf, sightings in sorted(touched.items()):
        if leaf not in noted and exists(head, f"skills/{leaf}/SKILL.md"):
            subject, path, _ = sightings[0]
            hint = next((h for _, _, h in sightings if h), "")
            problems.append(f"{path} changed ({subject}) but no changes/{leaf}/*.md note was added; "
                            f"add one, or a '{NO_NOTE_TRAILER}: <reason>' trailer{hint}")
    if git("rev-parse", head) == git("rev-parse", "HEAD"):
        problem = pending_notes_problem()
        if problem:
            problems.append(problem)
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args()
    problems = check_range(args.base, args.head)
    for problem in problems:
        print(f"check-release-boundary: FAIL {problem}", file=sys.stderr)
    if not problems:
        print("check-release-boundary: OK")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
