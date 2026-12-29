"""Hermetic tests for skills/skill-interop/scripts/audit-remote-skill.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "skill-interop" / "scripts" / "audit-remote-skill.py"


class AuditRemoteSkillTest(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
        )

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
        import importlib.util
        import urllib.request
        spec = importlib.util.spec_from_file_location("audit_mod", str(SCRIPT))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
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


if __name__ == "__main__":
    unittest.main()
