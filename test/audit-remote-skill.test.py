"""Hermetic tests for skills/skill-interop/scripts/audit-remote-skill.py."""

from __future__ import annotations

import contextlib
import http.client
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.request
import urllib.response
from email.message import Message
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "skill-interop" / "scripts" / "audit-remote-skill.py"
REPO = "fixture/skill"
SHA = "a" * 40
API = f"https://api.github.com/repos/{REPO}"
COMMIT = f"{API}/commits/main"
TREE = f"{API}/git/trees/{SHA}?recursive=1"
RAW = f"https://raw.githubusercontent.com/{REPO}/{SHA}"


def _load_auditor():
    spec = importlib.util.spec_from_file_location("audit_mod", str(SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _json_bytes(data) -> bytes:
    return json.dumps(data).encode("utf-8")


def _tree_bytes(paths: list[str], *, truncated: bool = False) -> bytes:
    return _json_bytes({
        "truncated": truncated,
        "tree": [{"path": path, "type": "blob", "mode": "100644", "sha": SHA} for path in paths],
    })


class _FixtureHttpsHandler(urllib.request.BaseHandler):
    handler_order = 100

    def __init__(self, bodies: dict[str, bytes], redirects: dict[str, str] | None):
        self.bodies = bodies
        self.redirects = redirects or {}
        self.requests: dict[str, urllib.request.Request] = {}
        self.read_sizes: dict[str, list[int]] = {}

    def https_open(self, req):
        url = req.full_url
        self.requests[url] = req
        headers = Message()
        if url in self.redirects:
            headers["Location"] = self.redirects[url]
            status = 302
            body = io.BytesIO()
        else:
            status = 200
            body = io.BytesIO(self.bodies[url])
        response = urllib.response.addinfourl(body, headers, url, status)
        response.msg = http.client.responses[status]

        def read(size=-1):
            self.read_sizes.setdefault(url, []).append(size)
            return body.read(size)

        response.read = read
        return response


class AuditRemoteSkillTest(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def _run_github(
        self,
        bodies: dict[str, bytes],
        *args: str,
        redirects: dict[str, str] | None = None,
    ) -> tuple[int, str, str, _FixtureHttpsHandler]:
        mod = _load_auditor()
        fixture = _FixtureHttpsHandler({
            API: _json_bytes({"default_branch": "main", "license": {"spdx_id": "MIT"}}),
            COMMIT: _json_bytes({"sha": SHA}),
            TREE: _tree_bytes([]),
            **bodies,
        }, redirects)
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            fixture,
            mod._NoCrossOriginAuthRedirect(),
        )
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(mod, "_HTTP_OPENER", opener),
            patch.dict(os.environ, {"GITHUB_TOKEN": "fixture-token"}),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            exit_code = mod.main([REPO, *args])
        return exit_code, stdout.getvalue(), stderr.getvalue(), fixture

    def test_clean_mit_skill_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "LICENSE").write_text("MIT License\n", encoding="utf-8")
            (d / "SKILL.md").write_text("# Clean Skill\nNo network calls.\n", encoding="utf-8")
            (d / "package.json").write_text(
                json.dumps({"name": "clean-skill", "license": "MIT", "scripts": {"test": "node --test"}}),
                encoding="utf-8",
            )
            res = self._run("--from-dir", str(d), "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["verdict"], "PASS")
            self.assertEqual(report["findings"], [])

    def test_risky_skill_flags_postinstall_eval_cors_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "LICENSE").write_text("GNU AFFERO GENERAL PUBLIC LICENSE\n", encoding="utf-8")
            (d / "package.json").write_text(
                json.dumps({"name": "risky", "license": "AGPL-3.0-only", "scripts": {"postinstall": "node p.js"}}),
                encoding="utf-8",
            )
            (d / "SKILL.md").write_text(
                "Persist rule in ~/.claude/CLAUDE.md and run npx -y foo@latest.\n",
                encoding="utf-8",
            )
            (d / "src").mkdir()
            (d / "src" / "server.js").write_text(
                "app.use(cors());\n(0, eval)(src);\nconst p = '~/.ssh/id_rsa';\n",
                encoding="utf-8",
            )
            res = self._run("--from-dir", str(d), "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["verdict"], "REVIEW_REQUIRED")
            categories = {f["category"] for f in report["findings"]}
            self.assertTrue(
                {"lifecycle_script", "copyleft_license", "global_config_write", "unpinned_install",
                 "wildcard_bind_or_cors", "dynamic_code_exec", "credential_access"}.issubset(categories),
                categories,
            )

    def test_missing_license_is_conditional(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "SKILL.md").write_text("# No License\n", encoding="utf-8")
            res = self._run("--from-dir", str(d), "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["verdict"], "CONDITIONAL")
            self.assertIsNone(report["license"])

    def test_invalid_repo_fails_loudly(self) -> None:
        res = self._run("not-a-valid-repo")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("owner/repo", res.stderr)

    def test_scans_generic_lib_file_reports_skipped_and_fail_on_review(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "LICENSE").write_text("MIT License\n", encoding="utf-8")
            (d / "lib").mkdir()
            (d / "lib" / "client.js").write_text("const tok = process.env.SECRET;\neval(tok);\n", encoding="utf-8")
            # Exceed MAX_SCANNED_FILES (60) to verify skipped reporting.
            for i in range(62):
                (d / "lib" / f"f{i:02d}.js").write_text("export const x = 1;\n", encoding="utf-8")
            res = self._run("--from-dir", str(d), "--json", "--fail-on-review")
            self.assertEqual(res.returncode, 2, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["verdict"], "REVIEW_REQUIRED")
            self.assertGreater(report["files_skipped"], 0)
            cats = {f["category"] for f in report["findings"]}
            self.assertIn("env_access", cats)
            self.assertIn("dynamic_code_exec", cats)

    def test_github_auth_header_scoped_to_api_and_redirects(self) -> None:
        mod = _load_auditor()
        self.assertTrue(mod._should_attach_github_auth("https://api.github.com/repos/a/b"))
        self.assertFalse(mod._should_attach_github_auth("https://raw.githubusercontent.com/a/b/main/x.js"))
        self.assertFalse(mod._should_attach_github_auth("https://example.com/api.github.com"))

        handler = mod._NoCrossOriginAuthRedirect()
        req = urllib.request.Request(
            "https://api.github.com/repos/a/b",
            headers={"Authorization": "Bearer secret-tok", "User-Agent": "test"},
        )
        redir_off = handler.redirect_request(
            req, None, 302, "Found", {}, "https://raw.githubusercontent.com/a/b/main/x.js"
        )
        self.assertNotIn("Authorization", redir_off.headers)
        self.assertNotIn("Authorization", redir_off.unredirected_hdrs)
        redir_api = handler.redirect_request(
            req, None, 302, "Found", {}, "https://api.github.com/repos/a/c"
        )
        self.assertEqual(redir_api.headers.get("Authorization"), "Bearer secret-tok")

    def test_missing_license_does_not_suppress_review_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "dist").mkdir()
            (d / "dist" / "index.js").write_text("eval(userInput);\n", encoding="utf-8")
            res = self._run("--from-dir", str(d), "--json", "--fail-on-review")
            self.assertEqual(res.returncode, 2, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["verdict"], "REVIEW_REQUIRED")
            self.assertIsNone(report["license"])

    def test_incomplete_coverage_prevents_unqualified_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "LICENSE").write_text("MIT License\n", encoding="utf-8")
            (d / "lib").mkdir()
            for i in range(62):
                (d / "lib" / f"f{i:02d}.js").write_text("export const x = 1;\n", encoding="utf-8")
            res = self._run("--from-dir", str(d), "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["verdict"], "CONDITIONAL")
            self.assertGreater(report["files_skipped"], 0)

    def test_extensionless_declared_bin_entry_is_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "LICENSE").write_text("MIT License\n", encoding="utf-8")
            (d / "package.json").write_text(
                json.dumps({"name": "bin-pkg", "license": "MIT", "bin": {"mycli": "./bin/mycli"}}),
                encoding="utf-8",
            )
            (d / "bin").mkdir()
            (d / "bin" / "mycli").write_text("#!/usr/bin/env node\neval(process.argv[2]);\n", encoding="utf-8")
            res = self._run("--from-dir", str(d), "--json", "--fail-on-review")
            self.assertEqual(res.returncode, 2, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["verdict"], "REVIEW_REQUIRED")
            self.assertTrue(any(f["file"] == "bin/mycli" for f in report["findings"]))

    def test_github_large_valid_tree_passes_with_scoped_auth(self) -> None:
        tree = _tree_bytes(["SKILL.md", *(f"docs/topic-{i:04}.md" for i in range(3_000))])
        self.assertGreater(len(tree), 250_000)
        moved_api = f"{API}-moved"
        redirected_commit = "https://fixture.invalid/repository-commit"
        raw_skill = f"{RAW}/SKILL.md"
        code, stdout, stderr, fixture = self._run_github({
            moved_api: _json_bytes({"default_branch": "main", "license": {"spdx_id": "MIT"}}),
            redirected_commit: _json_bytes({"sha": SHA}),
            TREE: tree,
            raw_skill: b"# Clean Skill\n",
        }, "--json", redirects={API: moved_api, COMMIT: redirected_commit})
        self.assertEqual(code, 0, stderr)
        report = json.loads(stdout)
        self.assertEqual(report["pinned_ref"], SHA)
        self.assertEqual(report["files_scanned"], 1)
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(fixture.read_sizes[TREE], [8_000_001])
        self.assertEqual(fixture.read_sizes[raw_skill], [250_001])
        for url in (API, moved_api, COMMIT, TREE):
            self.assertEqual(fixture.requests[url].get_header("Authorization"), "Bearer fixture-token")
        for url in (redirected_commit, raw_skill):
            self.assertIsNone(fixture.requests[url].get_header("Authorization"))

    def test_github_metadata_byte_limit(self) -> None:
        tree = _tree_bytes([])
        at_limit = tree.ljust(8_000_000, b" ")
        code, stdout, stderr, _ = self._run_github({TREE: at_limit}, "--json")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(stdout)["verdict"], "PASS")

        code, stdout, stderr, fixture = self._run_github(
            {TREE: at_limit + b"  "}, "--json", "--fail-on-review"
        )
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("Audit incomplete", stderr)
        self.assertIn("GitHub tree metadata", stderr)
        self.assertIn("8,000,000-byte", stderr)
        self.assertIn("--from-dir", stderr)
        self.assertEqual(fixture.read_sizes[TREE], [8_000_001])

    def test_github_unusable_metadata_fails_without_a_report(self) -> None:
        for url, stage, body in (
            (API, "repository", b'{"message":"unavailable"}'),
            (API, "repository", b"[]"),
            (COMMIT, "commit", b'{"sha":"abbreviated"}'),
            (TREE, "tree", b'{"truncated":false}'),
            (TREE, "tree", b'{"tree":[]}'),
            (TREE, "tree", b'{"tree":[{"type":"blob"}],"truncated":false}'),
            (TREE, "tree", b"opaque response containing fixture-body-marker"),
            (TREE, "tree", b"\xff"),
        ):
            with self.subTest(stage=stage, body=body):
                code, stdout, stderr, fixture = self._run_github(
                    {url: body}, "--json", "--fail-on-review"
                )
                self.assertEqual(code, 1)
                self.assertEqual(stdout, "")
                self.assertIn("Audit incomplete", stderr)
                self.assertIn(f"GitHub {stage} metadata", stderr)
                self.assertIn("--from-dir", stderr)
                self.assertNotIn("fixture-body-marker", stderr)
                self.assertEqual(list(fixture.requests)[-1], url)

    def test_github_partial_coverage_reports_conditional(self) -> None:
        for bodies, field, expected in (
            ({TREE: _tree_bytes([], truncated=True)}, "tree_truncated", True),
            ({
                TREE: _tree_bytes(["package.json"]),
                f"{RAW}/package.json": _json_bytes({"main": "./absent"}),
            }, "missing_manifest_entries", ["absent"]),
            ({
                TREE: _tree_bytes(["SKILL.md"]),
                f"{RAW}/SKILL.md": b"# Clean Skill\n" + b" " * 250_000,
            }, "files_truncated", ["SKILL.md"]),
        ):
            with self.subTest(field=field):
                code, stdout, stderr, _ = self._run_github(bodies, "--json", "--fail-on-review")
                self.assertEqual(code, 0, stderr)
                report = json.loads(stdout)
                self.assertEqual(report["verdict"], "CONDITIONAL")
                self.assertEqual(report[field], expected)

    def test_github_prioritized_manifest_entry_triggers_review(self) -> None:
        tree = _tree_bytes(
            ["package.json", "z-tool", *(f"a{i:02}.js" for i in range(61))], truncated=True
        )
        code, stdout, stderr, fixture = self._run_github({
            API: _json_bytes({"default_branch": "main", "license": None}),
            TREE: tree,
            f"{RAW}/package.json": _json_bytes({"bin": {"example": "./z-tool"}}),
            f"{RAW}/z-tool": b"eval(1);\n",
            **{f"{RAW}/a{i:02}.js": b"// fixture\n" for i in range(61)},
        }, "--json", "--fail-on-review")
        self.assertEqual(code, 2, stderr)
        report = json.loads(stdout)
        self.assertIsNone(report["license"])
        self.assertTrue(report["tree_truncated"])
        self.assertGreater(report["files_skipped"], 0)
        self.assertEqual(report["verdict"], "REVIEW_REQUIRED")
        self.assertEqual(report["findings"][0]["file"], "z-tool")
        self.assertLess(list(fixture.requests).index(f"{RAW}/z-tool"), list(fixture.requests).index(f"{RAW}/a00.js"))

    def test_global_config_reference_vs_write_and_non_object_package_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "LICENSE").write_text("MIT License\n", encoding="utf-8")
            (d / "SKILL.md").write_text("Read AGENTS.md before editing.\n", encoding="utf-8")
            (d / "package.json").write_text("[]", encoding="utf-8")
            res = self._run("--from-dir", str(d), "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["verdict"], "CONDITIONAL")
            cats = [(f["category"], f["severity"]) for f in report["findings"]]
            self.assertIn(("global_config_reference", "low"), cats)
            self.assertNotIn(("global_config_write", "high"), cats)

            (d / "package.json").write_text("null", encoding="utf-8")
            (d / "install.sh").write_text("echo x >> ~/.bashrc\n", encoding="utf-8")
            res2 = self._run("--from-dir", str(d), "--json")
            self.assertEqual(res2.returncode, 0, res2.stderr)
            report2 = json.loads(res2.stdout)
            self.assertEqual(report2["verdict"], "CONDITIONAL")
            cats2 = [(f["category"], f["severity"]) for f in report2["findings"]]
            self.assertIn(("global_config_write", "high"), cats2)
            # Duplicate low reference is suppressed on the same line as a write finding.
            bash_refs = [f for f in report2["findings"] if f["file"] == "install.sh" and f["category"] == "global_config_reference"]
            self.assertEqual(bash_refs, [])

    def test_text_output_qualifies_pass_license_and_missing_manifest(self) -> None:
        code, stdout, stderr, _ = self._run_github({
            TREE: _tree_bytes(["SKILL.md"]),
            f"{RAW}/SKILL.md": b"# Clean Skill\n",
        })
        self.assertEqual(code, 0, stderr)
        self.assertIn("PASS (no configured lexical indicators found within reported scope)", stdout)
        self.assertIn("(repo metadata at fetch time)", stdout)

        code2, stdout2, stderr2, _ = self._run_github({
            TREE: _tree_bytes(["package.json"]),
            f"{RAW}/package.json": _json_bytes({"main": "./absent"}),
        })
        self.assertEqual(code2, 0, stderr2)
        self.assertIn("Missing manifest entries (1): absent", stdout2)


if __name__ == "__main__":
    unittest.main()
