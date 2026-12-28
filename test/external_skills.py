"""Inspect the public GitHub packages in the external plugin catalog."""

import base64
import html
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import quote


CATALOG = Path(__file__).resolve().parents[1] / "catalog" / "external-plugins.json"
REPOSITORY_URL = re.compile(r"https://github\.com/([A-Za-z0-9-]+/[A-Za-z0-9._-]+?)(?:\.git)?")
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")
SKILL_NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?")
MANIFEST_PATHS = (".codex-plugin/plugin.json", ".claude-plugin/plugin.json")


class ApiFailure(ValueError):
    def __init__(self, endpoint, status):
        self.status = status
        super().__init__(f"{endpoint} returned HTTP {status}" if status else f"gh api failed for {endpoint}")


def github_api(endpoint, *, ref=None):
    args = ["gh", "api", "--hostname", "github.com", "--include", "--method", "GET", endpoint]
    if ref is not None:
        args.extend(["-f", f"ref={ref}"])
    completed = subprocess.run(args, capture_output=True, text=True, timeout=20)
    headers, _, body = completed.stdout.partition("\n\n")
    status = re.match(r"HTTP/\S+ (\d{3})\b", headers)
    if completed.returncode:
        raise ApiFailure(endpoint, int(status[1]) if status else None)
    try:
        return json.loads(body)
    except json.JSONDecodeError as error:
        raise ValueError(f"{endpoint} returned invalid JSON") from error


def read_content(contents, path):
    response = contents(path)
    if not isinstance(response, dict) or response.get("type") != "file" or response.get("encoding") != "base64":
        raise ValueError(f"{path} is not an encoded package file")
    content = response.get("content")
    if not isinstance(content, str):
        raise ValueError(f"{path} has no encoded content")
    try:
        return base64.b64decode("".join(content.split()), validate=True).decode("utf-8")
    except ValueError as error:
        raise ValueError(f"{path} has invalid file content") from error


def read_manifest(contents, prefix):
    for relative in MANIFEST_PATHS:
        path = prefix + relative
        try:
            payload = read_content(contents, path)
        except ApiFailure as error:
            if error.status != 404:
                raise
            continue
        try:
            manifest = json.loads(payload)
        except json.JSONDecodeError as error:
            raise ValueError(f"{path} has invalid JSON") from error
        if not isinstance(manifest, dict):
            raise ValueError(f"{path} must contain a plugin object")
        return path, manifest
    raise ValueError(f"{prefix or './'} has neither a Codex nor a Claude plugin manifest")


def skill_name(card):
    lines = card.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("missing SKILL.md frontmatter")
    close = lines.index("---", 1)
    matches = [line.partition(":")[2].strip() for line in lines[1:close] if line.startswith("name:")]
    if len(matches) != 1:
        raise ValueError("SKILL.md must declare one top-level name")
    name = matches[0]
    if len(name) >= 2 and name[0] in "\"'" and name[-1] == name[0]:
        return name[1:-1]
    return name


def check_plugin(plugin, api=github_api):
    name, source = plugin["name"], plugin["source"]
    if not SKILL_NAME.fullmatch(name):
        raise ValueError("invalid catalog plugin name")
    match = REPOSITORY_URL.fullmatch(source["url"])
    if not match or match[1].split("/")[1] in {".", ".."}:
        raise ValueError("source must point to a GitHub repository")
    repo = f"repos/{match[1]}"
    if "sha" in source:
        selector = commit = source["sha"]
    else:
        selector = source["ref"]
        commit = api(f"{repo}/commits/{quote(selector, safe='')}")["sha"]
    if not isinstance(commit, str) or not COMMIT_SHA.fullmatch(commit):
        raise ValueError("source must resolve to a full commit SHA")

    def contents(path):
        return api(f"{repo}/contents/{quote(path, safe='/')}", ref=commit)

    subdir = ""
    if source["source"] == "git-subdir":
        subdir = source["path"]
        if any(part in {"", ".", ".."} for part in subdir.split("/")) or "\\" in subdir:
            raise ValueError("source must name a relative package directory")
        if not isinstance(contents(subdir), list):
            raise ValueError(f"{subdir} is not a package directory")
    elif source["source"] != "url":
        raise ValueError("unsupported catalog source type")
    prefix = f"{subdir}/" if subdir else ""

    manifest_path, manifest = read_manifest(contents, prefix)
    if manifest.get("name") != name:
        raise ValueError(f"{manifest_path} declares name {manifest.get('name')!r}, expected {name!r}")
    version = manifest.get("version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError(f"{manifest_path} must declare a version")
    if "version" in plugin and version != plugin["version"]:
        raise ValueError(f"{manifest_path} declares version {version!r}, expected {plugin['version']!r}")

    skill_path = f"{prefix}skills/{name}/SKILL.md"
    actual_name = skill_name(read_content(contents, skill_path))
    if actual_name != name:
        raise ValueError(f"{skill_path} declares name {actual_name!r}, expected {name!r}")
    revision = commit if selector == commit else f"{selector} at {commit}"
    return f"{match[1]} {revision}, {subdir or 'repository root'}, version {version}"


def check_catalog(catalog, api=github_api):
    plugins = catalog["plugins"]
    if not isinstance(plugins, list):
        raise ValueError("external plugin catalog must contain a plugins list")

    results = []
    for plugin in plugins:
        name = plugin.get("name", "(unnamed plugin)") if isinstance(plugin, dict) else "(invalid entry)"
        try:
            detail = check_plugin(plugin, api)
        except (KeyError, TypeError, ValueError, OSError, subprocess.TimeoutExpired) as error:
            results.append((name, False, str(error)))
        else:
            results.append((name, True, detail))
    return results


def main():
    try:
        results = check_catalog(json.loads(CATALOG.read_text(encoding="utf-8")))
    except (KeyError, TypeError, ValueError, OSError) as error:
        results = [(CATALOG.name, False, str(error))]
    lines = ["## External skills availability", ""]
    for name, passed, detail in results:
        label = "PASS" if passed else "FAIL"
        safe_name, safe_detail = (html.escape(" ".join(str(value).splitlines())) for value in (name, detail))
        lines.append(f"- {label} <code>{safe_name}</code> — {safe_detail}")
    if not results:
        lines.append("The catalog has no external plugins.")
    summary = "\n".join(lines) + "\n"
    print(summary, end="")
    if summary_path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary_path).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    return int(any(not passed for _, passed, _ in results))


if __name__ == "__main__":
    raise SystemExit(main())
