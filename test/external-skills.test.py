#!/usr/bin/env python3
import base64
import json
import unittest
from unittest.mock import Mock, patch

from external_skills import ApiFailure, check_catalog, check_plugin, github_api


SHA = "a" * 40
REPO = "repos/example/widgets"
SUBDIR = "plugins/widgets"
NAME = "widgets"


def entry(*, pinned):
    source = {
        "source": "git-subdir",
        "url": "https://github.com/example/widgets.git",
        "path": SUBDIR,
        "ref": "release/latest",
    }
    plugin = {"name": NAME, "source": source}
    if pinned:
        source["sha"] = SHA
        plugin["version"] = "1.2.3"
    return plugin


def file_object(text):
    return {"type": "file", "encoding": "base64", "content": base64.b64encode(text.encode()).decode()}


def fixtures():
    return {
        SUBDIR: [],
        f"{SUBDIR}/.codex-plugin/plugin.json": file_object(json.dumps({"name": NAME, "version": "1.2.3"})),
        f"{SUBDIR}/skills/{NAME}/SKILL.md": file_object(f'---\nname: "{NAME}"\n---\n'),
    }


def fake_api(files, *, missing_status=404):
    def request(endpoint, *, ref=None):
        if endpoint == f"{REPO}/commits/release%2Flatest":
            return {"sha": SHA}
        if not endpoint.startswith(f"{REPO}/contents/") or ref != SHA:
            raise AssertionError((endpoint, ref))
        path = endpoint.removeprefix(f"{REPO}/contents/")
        if path not in files:
            raise ApiFailure(endpoint, missing_status)
        return files[path]

    return Mock(side_effect=request)


class ExternalSkillsTests(unittest.TestCase):
    def test_pin_wins_over_ref(self):
        api = fake_api(fixtures())
        check_plugin(entry(pinned=True), api)
        self.assertTrue(all(call.kwargs.get("ref") == SHA for call in api.call_args_list))

    def test_floating_ref_resolves_once_before_reading_files(self):
        api = fake_api(fixtures())
        check_plugin(entry(pinned=False), api)
        api.assert_any_call(f"{REPO}/commits/release%2Flatest")
        self.assertEqual(sum(not call.kwargs for call in api.call_args_list), 1)

    def test_claude_fallback_requires_a_missing_codex_manifest(self):
        files = fixtures()
        files[f"{SUBDIR}/.claude-plugin/plugin.json"] = files.pop(f"{SUBDIR}/.codex-plugin/plugin.json")
        check_plugin(entry(pinned=True), fake_api(files))
        with self.assertRaises(ApiFailure) as failed:
            check_plugin(entry(pinned=True), fake_api(files, missing_status=403))
        self.assertEqual(failed.exception.status, 403)

    def test_rejects_catalog_and_package_mismatches(self):
        wrong_files = (
            (SUBDIR, file_object("not a directory")),
            (f"{SUBDIR}/.codex-plugin/plugin.json", file_object('{"name": "wrong", "version": "1.2.3"}')),
            (f"{SUBDIR}/.codex-plugin/plugin.json", file_object('{"name": "widgets", "version": "3.2.1"}')),
            (f"{SUBDIR}/skills/{NAME}/SKILL.md", file_object("---\nname: wrong\n---\n")),
        )
        for path, replacement in wrong_files:
            with self.subTest(path=path, replacement=replacement):
                files = fixtures() | {path: replacement}
                with self.assertRaises(ValueError):
                    check_plugin(entry(pinned=True), fake_api(files))

    def test_catalog_reports_all_results_after_an_entry_fails(self):
        pinned = entry(pinned=True)
        pinned["version"] = "wrong"
        results = check_catalog({"plugins": [pinned, entry(pinned=False)]}, fake_api(fixtures()))
        self.assertEqual([passed for _, passed, _ in results], [False, True])

    @patch("external_skills.subprocess.run")
    def test_github_api_distinguishes_http_errors(self, run):
        run.return_value = Mock(returncode=1, stdout="HTTP/2.0 404 Not Found\n\n{}")
        with self.assertRaises(ApiFailure) as failed:
            github_api(f"{REPO}/contents/missing")
        self.assertEqual(failed.exception.status, 404)
        run.return_value = Mock(returncode=0, stdout='HTTP/2.0 200 OK\nContent-Type: application/json\n\n{"sha":"test"}')
        self.assertEqual(github_api(f"{REPO}/commits/main"), {"sha": "test"})


if __name__ == "__main__":
    unittest.main()
