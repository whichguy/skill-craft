#!/usr/bin/env python3
"""Turn pending change notes into one release commit.

Ordinary commits never edit versions or release output. They add a note:

  changes/<leaf>/<slug>.md
  ---
  bump: patch            # patch | minor | major, or `version: 1.2.3` to set it
  ---
  One or more lines describing the change for people who install the skill.

Plugin-level breaking or metadata changes may also add a note under:

  changes/plugin-<plugin>/<slug>.md

This command, run on a clean checkout:

  1. bumps each noted skill's `version:` in skills/<leaf>/SKILL.md (and the
     first line of skills/<leaf>/README.md when it ends with the old version);
  2. bumps affected plugin versions (and geminiExtension when any public plugin
     bumps) in catalog/plugins.json. Independently bumps shiploop-hooks when
     its Codex-only payload changes, and ships a matching shiploop version;
  3. prepends a CHANGELOG.md section with the plugin versions and skill notes,
     and deletes consumed notes;
  4. regenerates plugins/*, the host catalogs, gemini-extension.json, and the
     README inventory;
  5. commits everything with a `Skill-Craft-Release:` trailer.

A release that ships the shiploop skill also needs an E2E round on record for
every change it ships. Since the last release (every commit, before the first
one), each commit that changes skills/shiploop/ or changes/shiploop/ must come
before the latest commit touching test/shiploop_e2e/LEARNINGS.md, or carry a
`No-E2E-Round: <reason>` trailer (final message paragraph, non-empty reason).
Passing `--no-e2e-round <reason>` explicitly waives that preflight and records a
`No-E2E-Round: <reason>` trailer on the release commit itself.

It never pushes. Publish the commit with scripts/release-push.py.

Usage:
  release.py [--dry-run] [--date YYYY-MM-DD] [--no-e2e-round REASON]
"""

import argparse
import datetime
import io
import json
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANGES = ROOT / "changes"
CATALOG = ROOT / "catalog" / "plugins.json"
HOOK_PLUGIN = "shiploop-hooks"
HOOK_CATALOG = "catalog/shiploop-hooks.json"
HOOK_PACKAGE = f"plugins/{HOOK_PLUGIN}"
HOOK_MANIFEST = ".codex-plugin/plugin.json"
QC_UI_PLUGIN = "question-cards-ui"
QC_UI_CATALOG = "catalog/question-cards-ui.json"
QC_UI_PACKAGE = f"plugins/{QC_UI_PLUGIN}"
QC_UI_MANIFEST = ".antigravity-plugin/plugin.json"
GEMINI_MANIFEST = "gemini-extension.json"
SHARED_OUTPUTS = ("README.md", GEMINI_MANIFEST, ".agents/plugins/marketplace.json", *(
    f".{host}-plugin/marketplace.json" for host in ("antigravity", "claude", "cursor", "grok")
))
TRAILER = "Skill-Craft-Release"
E2E_LEAF = "shiploop"
E2E_JOURNAL = "test/shiploop_e2e/LEARNINGS.md"
NO_ROUND = "No-E2E-Round"
_NUM = r"0|[1-9]\d*"
_PRE = r"0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*"
SEMVER = re.compile(
    rf"({_NUM})\.({_NUM})\.({_NUM})(?:-((?:{_PRE})(?:\.(?:{_PRE}))*))?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?",
    re.ASCII,
)
FRONT = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)
CARD_VERSION = re.compile(r"\A(---\n(?:(?!---\n).*\n)*?version:[ \t]*)(\S+)([ \t]*\n)")
BUMPS = ("patch", "minor", "major")


class ReleaseError(Exception):
    pass


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def load_catalog():
    try:
        data = json.loads(CATALOG.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReleaseError(f"catalog/plugins.json unreadable or invalid: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("plugins"), list) or not data["plugins"]:
        raise ReleaseError("catalog/plugins.json must define a non-empty plugins list")
    return data


def read_note(path):
    match = FRONT.match(path.read_text())
    if not match:
        raise ReleaseError(f"{path.relative_to(ROOT)}: needs a --- front matter block with bump: or version:")
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.split("#", 1)[0].strip()
    body = match.group(2).strip()
    if not body:
        raise ReleaseError(f"{path.relative_to(ROOT)}: describe the change below the front matter")
    if "version" in fields and "bump" in fields:
        raise ReleaseError(f"{path.relative_to(ROOT)}: set bump: or version:, not both")
    if "version" in fields:
        if not SEMVER.fullmatch(fields["version"]):
            raise ReleaseError(f"{path.relative_to(ROOT)}: version must be semantic, got {fields['version']!r}")
    elif fields.get("bump") not in BUMPS:
        raise ReleaseError(f"{path.relative_to(ROOT)}: bump must be one of {', '.join(BUMPS)}")
    return fields, body


def semver(version):
    match = SEMVER.fullmatch(version)
    if not match:
        raise ReleaseError(f"current version {version!r} is not semantic")
    return int(match[1]), int(match[2]), int(match[3]), match[4]


def precedence(version):
    major, minor, patch, pre = semver(version)
    ids = tuple((0, int(part), "") if part.isdigit() else (1, 0, part) for part in pre.split(".")) if pre else ()
    return major, minor, patch, pre is None, ids


def bumped(version, bump):
    major, minor, patch, pre = semver(version)
    if pre:
        if bump == "major" and minor == patch == 0 or bump == "minor" and patch == 0:
            return f"{major}.{minor}.{patch}"
        if bump == "patch":
            parts = pre.split(".")
            if parts[-1].isdigit():
                parts[-1] = str(int(parts[-1]) + 1)
                return f"{major}.{minor}.{patch}-{'.'.join(parts)}"
            return f"{major}.{minor}.{patch}"
    if bump == "major":
        return f"{major + 1}.0.0"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def in_head(path):
    return subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"HEAD:{path}"],
                          capture_output=True).returncode == 0


def release_commits():
    rows = []
    for record in git("log", f"--format=%H%x1f%(trailers:key={TRAILER},valueonly)%x1e").split("\x1e"):
        sha, _, value = record.strip().partition("\x1f")
        if value.strip():
            rows.append((sha, value))
    return rows


def released_versions():
    """Return (released_plugins, released_skills, released_gemini) across Skill-Craft-Release trailers."""
    plugins = set()
    skills = set()
    gemini = set()
    for _, value in release_commits():
        for token in re.split(r"[,\s]+", value):
            if "@" not in token:
                continue
            if token.startswith("plugin:"):
                plugins.add(token[len("plugin:"):])
            elif token.startswith("gemini@"):
                gemini.add(token)
            elif token.startswith("skill-craft@"):
                plugins.add(token)
            else:
                skills.add(token)
    return plugins, skills, gemini


def never_released(leaf, catalog, released_skills):
    """True when the skill has never been released in its current channel."""
    internal = set(catalog.get("internalSkills") or [])
    if leaf in internal:
        return not any(tok.startswith(f"{leaf}@") for tok in released_skills)
    if not (catalog.get("plugins") or []):
        return not in_head(f"plugins/{leaf}/SKILL.md")
    return not any(in_head(f"plugins/{p['name']}/skills/{leaf}/SKILL.md") for p in catalog["plugins"])


def implied_bump(old, new):
    (a, b, _, _), (c, d, _, _) = semver(old), semver(new)
    return "major" if c != a else "minor" if d != b else "patch"


def e2e_round_missing(releases):
    if E2E_LEAF not in releases:
        return None
    last = next((sha for sha, _ in release_commits()), None)
    span = f"{last}..HEAD" if last else "HEAD"
    journal = git("log", "-1", "--format=%H", span, "--", E2E_JOURNAL).strip()
    after = [span, f"^{journal}"] if journal else [span]
    rows = git("log", "--no-merges", f"--format=%x1e%h %s%x00%(trailers:key={NO_ROUND},valueonly,unfold)", *after, "--",
               f"skills/{E2E_LEAF}/", f"changes/{E2E_LEAF}/")
    uncovered = [head for head, _, reasons in (row.partition("\0") for row in rows.split("\x1e") if row.strip())
                 if not reasons.strip()]
    if not uncovered and (journal or rows.strip()):
        return None
    since = f"since the last release ({last[:8]})" if last else "in the history before the first release"
    if not uncovered:
        return (f"{E2E_LEAF} would ship with no E2E round on record {since}.\n"
                f"  Add an entry to {E2E_JOURNAL} in a commit in that range, or\n"
                f"  add a '{NO_ROUND}: <reason>' trailer with a reason to a commit in that range "
                "(final message paragraph, next to Co-Authored-By).")
    where = f"after its latest E2E round ({journal[:8]})" if journal else f"with no E2E round on record {since}"
    return (f"{E2E_LEAF} would ship {len(uncovered)} change(s) committed {where}:\n"
            + "".join(f"  {head[:100]}\n" for head in uncovered)
            + f"  Add an entry to {E2E_JOURNAL} in a commit after them, or a '{NO_ROUND}: <reason>' trailer on each "
              "(final message paragraph, next to Co-Authored-By).\n"
            + "  Or pass '--no-e2e-round <reason>' to scripts/release.py to record a release-level waiver.")


def plan(catalog=None):
    """Validate pending skill and plugin notes and return (skill_releases, plugin_notes). Reads only."""
    note_paths = sorted(CHANGES.glob("*/*.md")) if CHANGES.is_dir() else []
    if not note_paths:
        return {}, {}
    if catalog is None:
        if CATALOG.is_file() or any(p.parent.name.startswith("plugin-") for p in note_paths):
            catalog = load_catalog()
        else:
            catalog = {"plugins": [], "internalSkills": []}
    plugin_names = {p["name"] for p in catalog["plugins"]}
    releases = {}
    plugin_notes = {}
    for path in note_paths:
        folder = path.parent.name
        fields, body = read_note(path)
        if folder.startswith("plugin-"):
            pname = folder[len("plugin-"):]
            if pname not in plugin_names:
                raise ReleaseError(f"{path.relative_to(ROOT)}: unknown plugin {pname!r}")
            entry = plugin_notes.setdefault(pname, {"notes": [], "bumps": [], "set": None})
            entry["notes"].append((path, body))
            if "version" in fields:
                if entry["set"] and entry["set"] != fields["version"]:
                    raise ReleaseError(f"changes/{folder}: notes set different versions")
                entry["set"] = fields["version"]
            else:
                entry["bumps"].append(fields["bump"])
            continue

        leaf = folder
        card = ROOT / "skills" / leaf / "SKILL.md"
        if not card.is_file():
            raise ReleaseError(f"{path.relative_to(ROOT)}: no skills/{leaf}/SKILL.md")
        entry = releases.setdefault(leaf, {"card": card, "notes": [], "bumps": [], "set": None})
        entry["notes"].append((path, body))
        if "version" in fields:
            if entry["set"] and entry["set"] != fields["version"]:
                raise ReleaseError(f"changes/{leaf}: notes set different versions")
            entry["set"] = fields["version"]
        else:
            entry["bumps"].append(fields["bump"])

    _, released_skills, _ = released_versions() if (releases or plugin_notes) else (set(), set(), set())
    for leaf, entry in releases.items():
        if entry["set"] and entry["bumps"]:
            raise ReleaseError(f"changes/{leaf}: notes mix bump: and version:; use one or the other")
        match = CARD_VERSION.match(entry["card"].read_text())
        if not match:
            raise ReleaseError(f"skills/{leaf}/SKILL.md has no front matter version")
        entry["old"] = match.group(2)
        bump = max(entry["bumps"], key=BUMPS.index) if entry["bumps"] else None
        entry["new"] = entry["set"] or bumped(entry["old"], bump)
        first_release = entry["new"] == entry["old"] and entry["set"] and never_released(leaf, catalog, released_skills)
        if not first_release and precedence(entry["new"]) <= precedence(entry["old"]):
            raise ReleaseError(f"skills/{leaf}: new version {entry['new']} is not above current {entry['old']}")
        if f"{leaf}@{entry['new']}" in released_skills:
            raise ReleaseError(f"skills/{leaf}: {entry['new']} was already released; "
                               f"add a changes/{leaf} note with version: above it")

    for pname, entry in plugin_notes.items():
        if entry["set"] and entry["bumps"]:
            raise ReleaseError(f"changes/plugin-{pname}: notes mix bump: and version:; use one or the other")
    return releases, plugin_notes


def build_packages(build_dir):
    subprocess.run([sys.executable, "-B", str(ROOT / "scripts/build-packages.py"), str(build_dir)],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def build_hook_package(package):
    derive = ROOT / "scripts" / "skill-frontmatter-to-plugin-json.js"
    subprocess.run(["node", str(derive), "--codex-hooks-out", str(package)],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def build_qc_ui_package(package):
    derive = ROOT / "scripts" / "skill-frontmatter-to-plugin-json.js"
    subprocess.run(["node", str(derive), "--antigravity-qc-out", str(package)],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def shared_output_drift(build_dir):
    for name in SHARED_OUTPUTS:
        built = build_dir / name
        current = ROOT / name
        if not current.is_file() or not built.is_file() or current.read_bytes() != built.read_bytes():
            return True
    return False


def drifted_targets(catalog, build_dir, *, fallback):
    """Identify which plugins (or gemini) drifted from source when no notes are pending."""
    drifted = set()
    for p in catalog["plugins"]:
        pname = p["name"]
        cur = ROOT / "plugins" / pname
        built = build_dir / "plugins" / pname
        if not cur.is_dir():
            drifted.add(pname)
            continue
        cmp = subprocess.run(
            ["diff", "-rq", "-x", "__pycache__", "-x", "*.pyc", "-x", ".ruff_cache", "-x", ".DS_Store",
             str(built), str(cur)],
            capture_output=True, text=True, check=False,
        )
        if cmp.returncode != 0:
            drifted.add(pname)
    if not drifted and fallback:
        # Shared catalog drift (e.g. external-plugins.json): bump skill-craft output-only.
        drifted.add("skill-craft")
    return drifted


def built_package_payload(package, prefix):
    """File paths, bytes, and Git executable bits at the current released version."""
    payload = {}
    for path in package.rglob("*"):
        if path.is_symlink():
            raise ReleaseError(f"unexpected symlink in {prefix}: {path.relative_to(package)}")
        if not path.is_file():
            continue
        name = path.relative_to(package).as_posix()
        payload[name] = (bool(path.stat().st_mode & stat.S_IXUSR), path.read_bytes())
    return payload


def released_package_payload(prefix):
    # Compare against the released tree so untracked artifacts cannot trigger a bump.
    tar = subprocess.run(["git", "-C", str(ROOT), "archive", "HEAD", prefix],
                         check=True, capture_output=True).stdout
    payload = {}
    with tarfile.open(fileobj=io.BytesIO(tar)) as archive:
        for member in archive:
            if member.isdir():
                continue
            name = member.name.removeprefix(prefix + "/")
            if not member.isfile():
                raise ReleaseError(f"unexpected Git tree entry in {prefix}: {name}")
            payload[name] = (bool(member.mode & stat.S_IXUSR), archive.extractfile(member).read())
    return payload


def built_hook_payload(package):
    return built_package_payload(package, HOOK_PACKAGE)


def released_hook_payload():
    return released_package_payload(HOOK_PACKAGE)


def plan_qc_ui_bundle(built, released_plugins):
    if not (ROOT / QC_UI_CATALOG).exists():
        return None
    if not (built / QC_UI_MANIFEST).is_file():
        raise ReleaseError(f"{QC_UI_CATALOG} exists but {QC_UI_PACKAGE} was not generated")
    try:
        version = json.loads((ROOT / QC_UI_CATALOG).read_text(encoding="utf-8"))["version"]
        semver(version)
        released = in_head(QC_UI_PACKAGE)
        if released:
            published = json.loads(git("show", f"HEAD:{QC_UI_PACKAGE}/{QC_UI_MANIFEST}"))["version"]
            if published != version:
                raise ReleaseError(f"{QC_UI_CATALOG} differs from the released version {published}")
        if released and built_package_payload(built, QC_UI_PACKAGE) == released_package_payload(QC_UI_PACKAGE):
            return None
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ReleaseError(f"invalid {QC_UI_PLUGIN} version or package: {exc}") from exc
    new = bumped(version, "patch") if released else version
    if f"{QC_UI_PLUGIN}@{new}" in released_plugins:
        raise ReleaseError(f"{QC_UI_PLUGIN}: {new} was already released")
    return {"old": version, "new": new, "skills": [], "notes": []}


def plan_hook_bundle(built, released_plugins):
    if not (ROOT / HOOK_CATALOG).exists():
        return None
    if not (built / HOOK_MANIFEST).is_file():
        raise ReleaseError(f"{HOOK_CATALOG} exists but {HOOK_PACKAGE} was not generated")
    try:
        version = json.loads((ROOT / HOOK_CATALOG).read_text(encoding="utf-8"))["version"]
        semver(version)
        released = in_head(HOOK_PACKAGE)
        if released:
            published = json.loads(git("show", f"HEAD:{HOOK_PACKAGE}/{HOOK_MANIFEST}"))["version"]
            if published != version:
                raise ReleaseError(f"{HOOK_CATALOG} differs from the released version {published}")
        if released and built_hook_payload(built) == released_hook_payload():
            return None
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ReleaseError(f"invalid {HOOK_PLUGIN} version or package: {exc}") from exc
    new = bumped(version, "patch") if released else version
    if f"{HOOK_PLUGIN}@{new}" in released_plugins:
        raise ReleaseError(f"{HOOK_PLUGIN}: {new} was already released")
    return {"old": version, "new": new, "skills": [], "notes": []}


def plan_bundles(catalog, releases, plugin_notes, released_plugins, released_gemini, *, drifted=()):
    """Return (plugin_bundles, gemini_bundle) for plugins/gemini shipping in this release."""
    bundles = {}
    bump_classes = []

    for p in catalog["plugins"]:
        pname = p["name"]
        old = p["version"]
        member_releases = {leaf: releases[leaf] for leaf in p["skills"] if leaf in releases}
        pnote = plugin_notes.get(pname)
        should_ship = bool(member_releases or pnote or pname in drifted or not in_head(f"plugins/{pname}"))
        if not should_ship:
            continue
        if not in_head(f"plugins/{pname}") and not pnote:
            new = old
        else:
            bumps = [b for entry in member_releases.values() for b in entry["bumps"]]
            bumps += [implied_bump(entry["old"], entry["new"]) for entry in member_releases.values() if entry["set"]]
            if pnote:
                if pnote["set"]:
                    new = pnote["set"]
                else:
                    bumps.extend(pnote["bumps"])
                    new = bumped(old, max(bumps, key=BUMPS.index))
            else:
                new = bumped(old, max(bumps, key=BUMPS.index) if bumps else "patch")
            if precedence(new) <= precedence(old):
                raise ReleaseError(f"{pname}: new version {new} is not above current {old}")
        if f"{pname}@{new}" in released_plugins:
            raise ReleaseError(f"{pname}: {new} was already released")
        bundles[pname] = {"old": old, "new": new, "skills": sorted(member_releases),
                          "notes": pnote["notes"] if pnote else []}
        bump_classes.append(implied_bump(old, new) if new != old else "patch")

    gem = catalog["geminiExtension"]
    gem_old = gem["version"]
    gem_bundle = None
    if not in_head(GEMINI_MANIFEST):
        gem_new = gem_old
        if f"gemini@{gem_new}" in released_gemini:
            raise ReleaseError(f"gemini: {gem_new} was already released")
        gem_bundle = {"old": gem_old, "new": gem_new}
    elif bundles:
        gem_bump = max(bump_classes, key=BUMPS.index)
        gem_new = bumped(gem_old, gem_bump)
        if precedence(gem_new) <= precedence(gem_old):
            raise ReleaseError(f"gemini: new version {gem_new} is not above current {gem_old}")
        if f"gemini@{gem_new}" in released_gemini:
            raise ReleaseError(f"gemini: {gem_new} was already released")
        gem_bundle = {"old": gem_old, "new": gem_new}

    return bundles, gem_bundle


def plan_all(no_e2e_round=None, *, check_drift=False):
    catalog = load_catalog()
    releases, plugin_notes = plan(catalog)
    released_plugins, _, released_gemini = released_versions()
    output_drift = False
    sync_script = ROOT / "scripts" / "sync-plugin-views.sh"
    if check_drift and not releases and not plugin_notes and sync_script.is_file():
        check = subprocess.run(["bash", str(sync_script), "--check"],
                               cwd=ROOT, capture_output=True)
        output_drift = check.returncode != 0
    drifted = set()
    with tempfile.TemporaryDirectory(prefix="release-drift-") as temp:
        build_dir = Path(temp) / "build"
        hook_package = build_dir / HOOK_PACKAGE
        qc_package = build_dir / QC_UI_PACKAGE
        hooks_enabled = (ROOT / HOOK_CATALOG).exists()
        qc_enabled = (ROOT / QC_UI_CATALOG).exists()
        if output_drift and (ROOT / "scripts/build-packages.py").is_file():
            build_packages(build_dir)
        else:
            if hooks_enabled:
                hook_package = Path(temp) / HOOK_PLUGIN
                build_hook_package(hook_package)
            if qc_enabled:
                qc_package = Path(temp) / QC_UI_PLUGIN
                build_qc_ui_package(qc_package)
        hook_bundle = plan_hook_bundle(hook_package, released_plugins)
        qc_bundle = plan_qc_ui_bundle(qc_package, released_plugins)
        if output_drift:
            if build_dir.is_dir():
                fallback = (not hooks_enabled and not qc_enabled) or (
                    hook_bundle is None and qc_bundle is None and shared_output_drift(build_dir)
                )
                drifted = drifted_targets(catalog, build_dir, fallback=fallback)
            else:
                drifted = {p["name"] for p in catalog["plugins"]}
    if hook_bundle:
        # The ordinary plugin's marker names the exact compatible companion.
        drifted.add("shiploop")
    bundles, gem_bundle = plan_bundles(catalog, releases, plugin_notes, released_plugins, released_gemini,
                                       drifted=drifted)
    if hook_bundle:
        bundles[HOOK_PLUGIN] = hook_bundle
    if qc_bundle:
        bundles[QC_UI_PLUGIN] = qc_bundle
    if no_e2e_round is not None:
        if not no_e2e_round.strip():
            raise ReleaseError("--no-e2e-round requires a non-empty reason")
        return catalog, releases, plugin_notes, bundles, gem_bundle
    missing = e2e_round_missing(releases)
    if missing:
        raise ReleaseError(missing)
    return catalog, releases, plugin_notes, bundles, gem_bundle


def apply(catalog, releases, plugin_notes, bundles, gem_bundle, date):
    for p in catalog["plugins"]:
        if p["name"] in bundles:
            p["version"] = bundles[p["name"]]["new"]
    if gem_bundle is not None:
        catalog["geminiExtension"]["version"] = gem_bundle["new"]
    CATALOG.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    if HOOK_PLUGIN in bundles:
        (ROOT / HOOK_CATALOG).write_text(json.dumps({"version": bundles[HOOK_PLUGIN]["new"]}, indent=2) + "\n",
                                         encoding="utf-8")
    if QC_UI_PLUGIN in bundles:
        (ROOT / QC_UI_CATALOG).write_text(json.dumps({"version": bundles[QC_UI_PLUGIN]["new"]}, indent=2) + "\n",
                                          encoding="utf-8")

    for leaf, entry in releases.items():
        card = entry["card"]
        card.write_text(CARD_VERSION.sub(lambda m, new=entry["new"]: m.group(1) + new + m.group(3), card.read_text(), count=1))
        guide = card.parent / "README.md"
        if guide.is_file():
            lines = guide.read_text().split("\n")
            if lines and lines[0].endswith(" " + entry["old"]):
                lines[0] = lines[0][: -len(entry["old"])] + entry["new"]
                guide.write_text("\n".join(lines))

    section = [f"## {date}", ""]
    for pname in sorted(bundles):
        b = bundles[pname]
        shipped = ", ".join(f"{s} {releases[s]['new']}" for s in b["skills"])
        section.extend([f"### {pname} {b['new']}", ""])
        if shipped:
            section.append(f"- Skills: {shipped}")
        for _, body in b["notes"]:
            section.extend(("- " if i == 0 else "  ") + line.rstrip() if line.strip() else ""
                           for i, line in enumerate(body.splitlines()))
        if pname == HOOK_PLUGIN:
            section.append("- Codex hook package generated from the ShipLoop hook declarations and runtime.")
        elif pname == QC_UI_PLUGIN:
            section.append("- Antigravity MCP App companion package for Question Cards.")
        elif not shipped and not b["notes"]:
            section.append("- Release output regenerated; no skill changed.")
        section.append("")

    internal = set(catalog.get("internalSkills") or [])
    internal_releases = sorted(leaf for leaf in releases if leaf in internal)
    if internal_releases and not bundles:
        shipped_int = ", ".join(f"{s} {releases[s]['new']}" for s in internal_releases)
        section.extend(["### internal skills", "", f"- Skills: {shipped_int}", ""])

    for leaf in sorted(releases):
        entry = releases[leaf]
        section.extend([f"### {leaf} {entry['new']}", ""])
        for _, body in entry["notes"]:
            section.extend(("- " if i == 0 else "  ") + line.rstrip() if line.strip() else ""
                           for i, line in enumerate(body.splitlines()))
        section.append("")

    log = ROOT / "CHANGELOG.md"
    previous = log.read_text() if log.is_file() else "# Changelog\n\nWritten by scripts/release.py.\n"
    head, sep, rest = previous.partition("\n## ")
    if sep and rest.startswith(f"{date}\n"):
        tail = "\n" + rest[len(date) + 1:].lstrip("\n")
    else:
        tail = "\n## " + rest if sep else ""
    log.write_text(head.rstrip("\n") + "\n\n" + "\n".join(section) + tail)

    for entry in list(releases.values()) + list(plugin_notes.values()):
        for path, _ in entry["notes"]:
            path.unlink()
        folder = entry["notes"][0][0].parent
        if folder.exists() and not any(folder.iterdir()):
            folder.rmdir()


def cut(catalog, releases, plugin_notes, bundles, gem_bundle, date, no_e2e_round=None):
    apply(catalog, releases, plugin_notes, bundles, gem_bundle, date)
    subprocess.run(["bash", str(ROOT / "scripts/sync-plugin-views.sh")], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["bash", str(ROOT / "scripts/sync-plugin-views.sh"), "--check"], cwd=ROOT, check=True)
    plugin_tokens = [(f"plugin:{pname}", b["new"]) for pname, b in sorted(bundles.items())]
    gemini_tokens = [("gemini", gem_bundle["new"])] if gem_bundle is not None else []
    skill_tokens = [(leaf, releases[leaf]["new"]) for leaf in sorted(releases)]
    all_tokens = plugin_tokens + gemini_tokens + skill_tokens
    summary_parts = [f"{pname} {b['new']}" for pname, b in sorted(bundles.items())] + [
        f"{leaf} {releases[leaf]['new']}" for leaf in sorted(releases)
    ]
    summary = ", ".join(summary_parts) if summary_parts else "output-only"
    paths = ("skills", "changes", "catalog/plugins.json", HOOK_CATALOG, QC_UI_CATALOG, "CHANGELOG.md", "README.md", GEMINI_MANIFEST,
             "plugins", ".antigravity-plugin", ".grok-plugin", ".cursor-plugin", ".claude-plugin", ".agents/plugins")
    git("add", "-A", "--", *[p for p in paths if (ROOT / p).exists() or git("ls-files", "--", p)])
    trailers = [f"{TRAILER}: " + ", ".join(f"{name}@{version}" for name, version in all_tokens)]
    if no_e2e_round:
        trailers.append(f"{NO_ROUND}: {' '.join(no_e2e_round.split())}")
    git("commit", "-q", "-m", f"release: {summary}", "-m", "\n".join(trailers))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="print the plan; change nothing")
    parser.add_argument("--date", default=datetime.date.today().isoformat())
    parser.add_argument("--no-e2e-round", default=None, metavar="REASON",
                        help="waive ShipLoop E2E preflight and record a No-E2E-Round trailer on the release commit")
    args = parser.parse_args()
    try:
        catalog, releases, plugin_notes, bundles, gem_bundle = plan_all(
            no_e2e_round=args.no_e2e_round, check_drift=True
        )
        for leaf, entry in sorted(releases.items()):
            print(f"release: {leaf} {entry['old']} -> {entry['new']} ({len(entry['notes'])} note(s))")
        if not releases and not plugin_notes:
            if not bundles and gem_bundle is None:
                print("release: no pending notes under changes/; nothing to release")
                return 0
            if args.dry_run:
                desc = ", ".join(f"{k} {v['old']} -> {v['new']}" for k, v in sorted(bundles.items()))
                print(f"release: output drift; would cut an output-only release ({desc})")
                return 0
            print("release: no pending notes, but release output differs from source; cutting an output-only release")
        for pname, b in sorted(bundles.items()):
            print(f"release: plugin {pname} {b['old']} -> {b['new']}")
        if gem_bundle is not None:
            print(f"release: gemini-extension {gem_bundle['old']} -> {gem_bundle['new']}")
        if args.dry_run:
            return 0
        if git("status", "--porcelain=v1", "--untracked-files=all"):
            raise ReleaseError("checkout must be clean; commit or set aside other work first")
        head = git("rev-parse", "HEAD").strip()
        try:
            cut(catalog, releases, plugin_notes, bundles, gem_bundle, args.date, no_e2e_round=args.no_e2e_round)
        except BaseException:
            if git("rev-parse", "HEAD").strip() == head:
                git("reset", "-q", "--hard", "HEAD")
                git("clean", "-fdq")
                print("release: failed; checkout restored to HEAD (notes kept)", file=sys.stderr)
            raise
        print(f"release: committed {git('rev-parse', '--short', 'HEAD').strip()}; publish with scripts/release-push.py")
        return 0
    except (ReleaseError, subprocess.CalledProcessError) as exc:
        print(f"release: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
