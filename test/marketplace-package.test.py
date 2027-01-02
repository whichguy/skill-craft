#!/usr/bin/env python3
"""Package acceptance must fail closed before a host tries to load a skill."""
import importlib.util
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import package_build

ROOT = Path(__file__).resolve().parents[1]
# plugins/ is release output; package tests read a build of the current source.
PLUGINS = package_build.plugins()
SPEC = importlib.util.spec_from_file_location("package_check", ROOT / "scripts/check-marketplace-packages.py")
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


class PackageTests(unittest.TestCase):
    def test_shiploop_graph_check_library_ships_beside_its_verb(self):
        # backchain_graph moved from the retired Backchain skill into ShipLoop (2026-11-16); the backchain-check verb
        # imports it from its own directory, so a package that dropped the library would fail here.
        scripts = PLUGINS / "shiploop/skills/shiploop/scripts"
        loaded = subprocess.run([sys.executable, "-I", "-B", "-c",
                                 "import sys; sys.path.insert(0, sys.argv[1]); import shiploop_backchain_graph as check; "
                                 "print(check.graph.__file__)", str(scripts)],
                                cwd=self.temp.name, capture_output=True, text=True)
        self.assertEqual(loaded.returncode, 0, loaded.stderr)
        self.assertEqual(Path(loaded.stdout.strip()).resolve(), (scripts / "backchain_graph.py").resolve())

    def test_generated_agent_routers_bind_the_selected_installed_card(self):
        for plugin, name in (("shiploop", "shiploop"), ("skill-craft", "skill-interop")):
            text = (PLUGINS / plugin / "agents" / f"{name}.md").read_text()
            self.assertIn("selected by the host", text)
            self.assertIn("absolute", text)
            self.assertNotIn("`skills/", text)
        in_parallel = (PLUGINS / "shiploop" / "agents" / "in-parallel.md").read_text()
        self.assertIn("selected `in-parallel`", in_parallel)
        self.assertIn("absolute", in_parallel)
        self.assertNotIn("`skills/", in_parallel)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="marketplace package ")
        self.addCleanup(self.temp.cleanup)
        self.package = Path(self.temp.name) / "sample"
        self.skill = self.package / "skills/sample"
        self.skill.mkdir(parents=True)
        self.skill.joinpath("SKILL.md").write_text(
            "---\nname: sample\nversion: 1.2.3\nlicense: MIT\n"
            "metadata:\n  skill_craft:\n    kind: prompt-only\n---\n\n# Sample\n"
        )
        self.package.joinpath("LICENSE").write_text("MIT License\nfixture terms\n")
        self.package.joinpath("README.md").write_text("# Sample\nInstall and use this skill.\n")
        self.manifest = {"name": "sample", "version": "1.2.3", "description": "A sample skill", "license": "MIT"}
        self.write_manifest(".claude-plugin", self.manifest)
        self.codex = dict(
            self.manifest,
            skills="./skills/",
            interface={
                "displayName": "Sample",
                "shortDescription": "Sample package",
                "longDescription": "A complete sample package for offline validation.",
                "developerName": "Skill Craft",
                "category": "Productivity",
                "capabilities": ["Read"],
                "defaultPrompt": ["Use $sample for this task."],
            },
        )
        self.write_manifest(".codex-plugin", self.codex)

    def write_manifest(self, directory, value):
        target = self.package / directory / "plugin.json"
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(value))

    def check(self):
        return CHECK.validate_package(self.package)

    def assert_bad(self, text):
        self.assertTrue(any(text in error for error in self.check()), self.check())

    def test_complete_package(self):
        self.assertEqual([], self.check())

    def test_missing_license(self):
        self.package.joinpath("LICENSE").unlink()
        self.assert_bad("LICENSE")

    def test_empty_readme(self):
        self.package.joinpath("README.md").write_text("")
        self.assert_bad("README.md")

    def test_missing_codex_adapter(self):
        shutil.rmtree(self.package / ".codex-plugin")
        self.assert_bad(".codex-plugin/plugin.json")

    def test_manifest_identity_drift(self):
        self.write_manifest(".codex-plugin", dict(self.codex, version="1.2.4"))
        self.assert_bad("version")

    def test_codex_interface_requires_complete_metadata(self):
        codex = dict(self.codex, interface=dict(self.codex["interface"]))
        codex["interface"].pop("category")
        self.write_manifest(".codex-plugin", codex)
        self.assert_bad("Codex interface category")

    def test_manifest_name_not_folder(self):
        self.write_manifest(".claude-plugin", dict(self.manifest, name="wrong"))
        self.assert_bad("name")

    def test_skill_version_drift(self):
        # A bundled skill keeps its own version independent of the plugin
        # manifest's version (each skill in the bundle ships its own line), so
        # the invariant here is that the card's version is still valid semver.
        card = self.skill / "SKILL.md"
        card.write_text(card.read_text().replace("1.2.3", "1.2"))
        self.assert_bad("version must be semantic version")

    def test_missing_skill(self):
        self.skill.joinpath("SKILL.md").unlink()
        self.assert_bad("SKILL.md")

    def test_nested_public_skill(self):
        nested = self.skill / "runtime/nested/SKILL.md"
        nested.parent.mkdir(parents=True)
        nested.write_text("---\nname: nested\n---\n")
        self.assert_bad("additional public SKILL.md")

    def test_missing_declared_component(self):
        self.write_manifest(".codex-plugin", dict(self.codex, apps="./missing.json"))
        self.assert_bad("missing.json")

    def test_escaping_component(self):
        self.write_manifest(".codex-plugin", dict(self.codex, skills="../elsewhere"))
        self.assert_bad("confined")

    def test_symlink_payload_rejected(self):
        self.skill.joinpath("outside").symlink_to(Path(self.temp.name))
        self.assert_bad("symlink")

    def test_symlink_is_rejected_before_package_content_is_read(self):
        target = Path(self.temp.name) / "linked-readme"
        target.write_text("linked content\n")
        self.package.joinpath("README.md").unlink()
        self.package.joinpath("README.md").symlink_to(target)
        self.package.joinpath(".codex-plugin/plugin.json").write_text("{")
        errors = self.check()
        self.assertTrue(any("residual symlink" in error for error in errors), errors)
        self.assertFalse(any("invalid JSON" in error for error in errors), errors)

    def test_script_kind_requires_payload(self):
        card = self.skill / "SKILL.md"
        card.write_text(card.read_text().replace("prompt-only", "script-backed"))
        self.assert_bad("script-backed")

    def test_script_kind_rejects_placeholder_files(self):
        card = self.skill / "SKILL.md"
        card.write_text(card.read_text().replace("prompt-only", "script-backed"))
        scripts = self.skill / "scripts"
        scripts.mkdir()
        scripts.joinpath("README.md").write_text("not an entrypoint\n")
        scripts.joinpath(".DS_Store").write_bytes(b"not an entrypoint")
        self.assert_bad("runnable bundled script")

    def test_unknown_extensionless_shebang_requires_executable_mode(self):
        card = self.skill / "SKILL.md"
        card.write_text(card.read_text().replace("prompt-only", "script-backed"))
        scripts = self.skill / "scripts"
        scripts.mkdir()
        entrypoint = scripts / "run"
        entrypoint.write_text("#!/usr/bin/env python3\nprint('fixture')\n")
        entrypoint.chmod(0o644)
        self.assert_bad("not executable")

    def test_absolute_interpreter_shebangs_are_recognized(self):
        self.assertEqual("python3", CHECK.script_interpreter(Path("run"), "#!/usr/bin/python3\n"))
        self.assertEqual("bash", CHECK.script_interpreter(Path("run"), "#!/bin/bash\n"))

    def test_declared_entrypoint_must_exist_and_match_its_interpreter(self):
        card = self.skill / "SKILL.md"
        card.write_text(card.read_text().replace("prompt-only", "script-backed"))
        scripts = self.skill / "scripts"
        scripts.mkdir()
        scripts.joinpath("README.md").write_text("not an entrypoint\n")
        inventory = {"sample": {"scripts/run": "python3"}}
        with mock.patch.object(CHECK, "NATIVE_SCRIPT_ENTRYPOINTS", inventory, create=True):
            self.assert_bad("declared entrypoint")

    def test_extensionless_python_entrypoint_can_be_interpreter_invoked(self):
        card = self.skill / "SKILL.md"
        card.write_text(card.read_text().replace("prompt-only", "script-backed"))
        scripts = self.skill / "scripts"
        scripts.mkdir()
        entrypoint = scripts / "run"
        entrypoint.write_text("#!/usr/bin/env python3\nprint('fixture')\n")
        entrypoint.chmod(0o644)
        inventory = {"sample": {"scripts/run": "python3"}}
        with mock.patch.object(CHECK, "NATIVE_SCRIPT_ENTRYPOINTS", inventory, create=True):
            self.assertEqual([], self.check())

    def test_declared_shell_entrypoint_rejects_wrong_interpreter(self):
        card = self.skill / "SKILL.md"
        card.write_text(card.read_text().replace("prompt-only", "script-backed"))
        scripts = self.skill / "scripts"
        scripts.mkdir()
        scripts.joinpath("run").write_text("#!/usr/bin/env python3\nprint('fixture')\n")
        inventory = {"sample": {"scripts/run": "bash"}}
        with mock.patch.object(CHECK, "NATIVE_SCRIPT_ENTRYPOINTS", inventory, create=True):
            self.assert_bad("expected bash")

    def test_improve_native_inventory_requires_ephemeral_runtime(self):
        source = PLUGINS / "shiploop"
        with tempfile.TemporaryDirectory(prefix="marketplace improve ") as temporary:
            package = Path(temporary) / "shiploop"
            shutil.copytree(source, package)
            runtime = package / "skills/improve/runtime/until-loop/scripts/until_loop_ephemeral.py"
            self.assertTrue(runtime.is_file())
            runtime.unlink()
            errors = CHECK.validate_package(package)
        self.assertTrue(
            any(
                "declared entrypoint "
                "runtime/until-loop/scripts/until_loop_ephemeral.py is missing" in error
                for error in errors
            ),
            errors,
        )

    def test_python_helper_syntax_checked_without_execution(self):
        scripts = self.skill / "scripts"
        scripts.mkdir()
        scripts.joinpath("helper.py").write_text("def broken(:\n")
        self.assert_bad("invalid Python")

    def test_undeclared_python_side_effect_not_executed(self):
        scripts = self.skill / "scripts"
        scripts.mkdir()
        scripts.joinpath("helper.py").write_text("raise RuntimeError('never execute during validation')\n")
        self.assertEqual([], self.check())

    def test_invalid_json_is_diagnostic(self):
        self.package.joinpath(".codex-plugin/plugin.json").write_text("{")
        self.assert_bad("invalid JSON")

    def test_every_generated_source_package_passes(self):
        # Every public skill ships in its assigned plugin in catalog/plugins.json;
        # internalSkills stay excluded from all plugin packages.
        leaves = sorted(path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md"))
        self.assertTrue(leaves)
        catalog = json.loads((ROOT / "catalog" / "plugins.json").read_text(encoding="utf-8"))
        internal = set(catalog.get("internalSkills") or [])
        public_leaves = sorted(set(leaves) - internal)
        bundled = []
        for p in catalog["plugins"]:
            pkg = PLUGINS / p["name"]
            skills = sorted(path.parent.name for path in (pkg / "skills").glob("*/SKILL.md"))
            self.assertEqual(skills, sorted(p["skills"]))
            self.assertFalse(set(skills) & internal)
            self.assertEqual([], CHECK.validate_package(pkg))
            bundled.extend(skills)
        self.assertEqual(sorted(bundled), public_leaves)

    def test_default_run_covers_every_leaf(self):
        # The default run validates the public skill packs and the Codex companion,
        # checks Antigravity zip digests, and verifies root gemini-extension.json.
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/check-marketplace-packages.py"),
             "--root", str(package_build.packages_root())],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("OK shiploop: complete marketplace payload", result.stdout)
        self.assertIn("OK skill-craft: complete marketplace payload", result.stdout)
        self.assertIn("OK shiploop-hooks: complete marketplace payload", result.stdout)

    def test_codex_hooks_companion_contains_no_skill_or_escaping_hook(self):
        companion = Path(self.temp.name) / "shiploop-hooks"
        shutil.copytree(PLUGINS / "shiploop-hooks", companion)
        self.assertEqual([], CHECK.validate_package(companion))
        hooks = companion / "hooks/codex.json"
        data = json.loads(hooks.read_text())
        stop = data["hooks"]["Stop"][0]["hooks"][0]
        stop["command"] = "$PLUGIN_ROOT/skills/shiploop/scripts/../shiploop-keepalive-stop"
        hooks.write_text(json.dumps(data))
        errors = CHECK.validate_package(companion)
        self.assertTrue(any("command must run an executable" in error for error in errors), errors)

        shutil.copyfile(self.skill / "SKILL.md", companion / "skills/shiploop/scripts/SKILL.md")
        errors = CHECK.validate_package(companion)
        self.assertTrue(any("additional public SKILL.md" in error for error in errors), errors)

    def test_plan_dispatcher_declares_its_node_entrypoint(self):
        self.assertEqual({"scripts/dispatch.js": "node"}, CHECK.NATIVE_SCRIPT_ENTRYPOINTS["plan-dispatcher"])
        self.assertEqual([], CHECK.validate_package(PLUGINS / "shiploop"))

    def test_delivery_cost_and_review_contract(self):
        # Package guard only. Exercise decisions separately with fresh readers.
        skills = PLUGINS / "skill-craft/skills"
        shared = (skills / "agentic-execution/SKILL.md").read_text(encoding="utf-8")
        delivery = (skills / "finish-feature/SKILL.md").read_text(encoding="utf-8")
        for rule in ("accepted features", "all attempts", "shared overhead once",
                     "cache reads", "unknown costs", "small supported net gains",
                     "independent contrarian reviews fresh and read-only"):
            self.assertIn(rule, shared)
        for rule in ("$agentic-execution", "cost per completed feature",
                     "separate closure challenge", "dated corrections",
                     "authoritative reconciliation"):
            self.assertIn(rule, delivery)

    def test_result_reconciliation_contract(self):
        skills = PLUGINS / "skill-craft/skills"
        selector = (skills / "scoped-test/SKILL.md").read_text()
        runner = (skills / "test-runner/SKILL.md").read_text()
        self.assertIn("approved result reconciliation helper", selector)
        for rule in ("each attempt separately", "already in the named set once",
                     "duplicate cannot replace an absent case", "missing required setup",
                     "observed failures as FAIL", "Use only the supplied procedure",
                     "preflight and all terminal observations", "malformed IDs",
                     "INCOMPLETE in either order", "later authorized attempt"):
            self.assertIn(rule, runner)

    def test_shape_acceptance_uses_independent_cases_and_attempts(self):
        root = PLUGINS / "skill-craft/skills/shape-and-ship"
        guide = (root / "references/acceptance.md").read_text(encoding="utf-8")
        packet = json.loads(guide.split("```json\n")[1].split("```")[0])
        script = root / "scripts/acceptance.py"
        spec = importlib.util.spec_from_file_location("acceptance", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        expected, events = packet["expected"], packet["events"]
        first = events[0]

        def check(rows, cases=expected):
            return module.reconcile(cases, rows)

        self.assertEqual(check(events)["gaps"], {"deny": "missing"})
        second = dict(first, case="deny", seq=2, actor="guest", outcome="denied", proof="r5")
        both = [first, second]
        self.assertTrue(check(both)["consistent"])
        for field in ("source", "actor", "outcome", "revision", "target"):
            changed = dict(expected, read=dict(expected["read"], **{field: "new"}))
            self.assertEqual(check(both, changed)["gaps"], {"read": "stale"})
        held = dict(expected, deny=dict(expected["deny"], state="held"))
        self.assertEqual(check(both, held)["gaps"], {"deny": "held"})
        self.assertFalse(check([], {"past": dict(held["deny"], state="excluded")})["consistent"])
        for status in ("skipped", "blocked", "unknown", "pending", "fail"):
            self.assertFalse(check([first, dict(second, status=status)])["consistent"])
        failure = dict(second, status="fail")
        for a, b in ((failure, second), (second, failure)):
            conflict = [first, a, dict(b, seq=3)]
            self.assertEqual(check(conflict)["gaps"], {"deny": "conflict"})
            retry = conflict + [dict(second, attempt="run2", proof="r6", seq=4)]
            self.assertTrue(check(retry)["consistent"])
        for bad in (dict(first, task="other"), dict(first, case="extra"), dict(first, seq=2), dict(first, proof="")):
            with self.assertRaises(ValueError):
                check([bad])
        for payload, code in [(json.dumps(packet), 1), ('{"expected":{},"expected":{}}', 2),
                              ('{"private":"do-not-echo"}', 2),
                              (json.dumps(dict(packet, events=both)), 2),
                              (json.dumps(dict(packet, length=2, events=both)), 0)]:
            result = subprocess.run([sys.executable, "-I", "-B", str(script)],
                                    input=payload, capture_output=True, text=True, cwd=self.temp.name)
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertEqual(json.loads(result.stdout)["consistent"], code == 0)
            self.assertNotIn("do-not-echo", result.stdout + result.stderr)

    def test_guided_success_does_not_close_an_ordinary_request(self):
        root = PLUGINS / "skill-craft/skills/shape-and-ship"
        guide = (root / "references/acceptance.md").read_text(encoding="utf-8")
        packet = json.loads(guide.split("```json\n")[2].split("```")[0])
        ordinary, guided = packet["events"]
        cases = packet["expected"]

        def check(rows, gaps, expected=cases):
            payload = dict(packet, expected=expected, length=len(rows), events=rows)
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(root / "scripts/acceptance.py")],
                input=json.dumps(payload), capture_output=True, text=True, cwd=self.temp.name)
            self.assertEqual(result.returncode, int(bool(gaps)), result.stderr)
            self.assertEqual(json.loads(result.stdout)["gaps"], gaps)

        check(packet["events"], {"ordinary": "fail"})
        check([dict(guided, seq=1)], {"ordinary": "missing"})
        check([ordinary, dict(guided, case="ordinary")], {"ordinary": "stale"})
        check(packet["events"], {"ordinary": "held"},
              dict(cases, ordinary=dict(cases["ordinary"], state="held")))
        check(packet["events"], {"ordinary": "fail"},
              dict(cases, guided=dict(cases["guided"], state="required")))
        retry = dict(ordinary, seq=3, attempt="run3", status="pass", proof="p3")
        check([ordinary, guided, retry], {})
        check([ordinary, dict(guided, status="fail"), retry], {})

    def test_shape_groups_only_current_case_evidence(self):
        script = PLUGINS / "skill-craft/skills/shape-and-ship/scripts/acceptance.py"
        base = dict(task="a", source="request", actor="member", target="stage", revision="v1")
        packet = {"expected": {}, "journeys": {}, "events": []}
        for i in range(18):
            for outcome in ("draft", "reply"):
                name = f"{outcome}{i}"
                row = dict(base, outcome=outcome)
                packet["expected"][name] = dict(row, state="required")
                packet["journeys"][name] = f"path{i}"
                if i < 10 or i < 16 and outcome == "reply":
                    packet["events"].append(dict(row, case=name, seq=len(packet["events"]) + 1,
                                                 attempt=name, status="pass", proof=name))

        def run(code):
            packet["length"] = len(packet["events"])
            proc = subprocess.run([sys.executable, "-I", "-B", str(script)],
                                  input=json.dumps(packet), text=True, capture_output=True)
            self.assertEqual(proc.returncode, code, proc.stderr)
            return json.loads(proc.stdout)

        result = run(1)
        self.assertEqual(result["counts"], {"pass": 26, "missing": 10})
        self.assertEqual(result["journeys"]["counts"], {"all_passed": 10, "partial": 6, "missing": 2})
        self.assertEqual(result["gaps"]["draft10"], "missing")
        # Separate proof of both steps cannot replace a joint transaction.
        packet["expected"]["joint"] = dict(base, outcome="linked", state="required")
        self.assertIn("error", run(2))
        packet["journeys"]["joint"] = "path0"
        packet["expected"]["draft1"]["state"] = "held"
        for name in ("draft2", "reply2"):
            packet["expected"][name]["state"] = "excluded"
        packet["expected"]["reply10"]["revision"] = "v2"
        packet["events"].append(dict(packet["events"][-1], seq=27, status="fail"))
        result = run(1)
        groups = result["journeys"]["by_id"]
        self.assertEqual(groups["path0"], "partial")
        self.assertEqual(groups["path1"], "partial")
        self.assertEqual(groups["path2"], "excluded")
        self.assertEqual(groups["path10"], "unresolved")
        self.assertEqual(groups["path15"], "unresolved")
        self.assertEqual(result["gaps"]["reply15"], "conflict")
        self.assertEqual(result["gaps"]["reply10"], "stale")
        self.assertEqual(result["gaps"]["draft1"], "held")
        packet["journeys"]["joint"] = ""
        self.assertIn("error", run(2))

    def test_shape_and_ship_delivery_boundaries(self):
        # Check the delivered instructions. Separate scenario runs test interpretation.
        root = PLUGINS / "skill-craft/skills"
        body = (root / "shape-and-ship/SKILL.md").read_text(encoding="utf-8")
        for companion in ("compare-ui", "finish-feature", "question-cards"):
            self.assertIn(f"`{companion}`", body)
            self.assertTrue((root / companion / "SKILL.md").is_file())
        for boundary in ("user or project has established", "one detail alone",
                         "plan-only", "separate permission", "one coordinator",
                         "Leave unrelated Goals intact", "Publish only where authorized"):
            self.assertIn(boundary, body)
        self.assertNotIn("breezybot", body.lower())

    def test_shape_packaged_journey_route(self):
        root = PLUGINS / "skill-craft/skills/shape-and-ship"
        body = (root / "SKILL.md").read_text(encoding="utf-8")
        routes = re.findall(r"\[[^\]]+\]\((references/journeys\.md)\)", body)
        self.assertTrue(routes, "Missing journey guide route")
        for route in routes:
            self.assertTrue((root / route).read_text(encoding="utf-8").strip())

    def test_codex_goal_recovery_is_reachable_on_reload(self):
        # Check package routing. Separate scenario replay tests interpretation.
        finish = PLUGINS / "skill-craft/skills/finish-feature"
        entry = (finish / "SKILL.md").read_text(encoding="utf-8")
        routes = [line for line in entry.splitlines() if line.startswith("| **")
                  and "#codex-goal-checks" in line]
        self.assertEqual(len(routes), 1)
        self.assertTrue(routes[0].startswith("| **Codex** |"))
        link = re.search(r"\]\((references/[^#]+)#(codex-goal-checks)\)", routes[0])
        self.assertIsNotNone(link)
        page, anchor = link.groups()
        content = (finish / page).read_text(encoding="utf-8")
        self.assertIn(anchor, [title.lower().replace(" ", "-")
                               for title in re.findall(r"^## (.+)$", content, re.M)])

    def test_question_cards_package_preserves_decision_context(self):
        root = PLUGINS / "skill-craft/skills/question-cards"
        self.assertIn("`shape-and-ship`", (root / "SKILL.md").read_text())
        options = [[label] + ["detail"] * 6 for label in ("Notify", "Wait", "Escalate")]
        fit = {"strength": "Narrow", "priority": "Speed before convenience",
               "confidence": "Low", "evidence": "No observations yet",
               "options": [["Strong", "a receipt suffices"], ["Strong", "timing is binding"],
                           ["Conditional", "only a manager can verify"]]}
        row = ["Reply", "What should happen?", options, {"basis": "Timely", "comparison": fit}]

        def run(script, data, *args):
            return subprocess.run([sys.executable, "-B", root / "scripts" / script, *args],
                                  input=json.dumps(data), capture_output=True, text=True)

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "original.html"
            result = run("render.py", [row], "--skill", "skill-craft:question-cards", source)
            self.assertEqual(result.returncode, 0, result.stderr)
            fragment = source.read_text()
            snapshot = {"round": re.search(r'id="(qc-[a-f0-9]+)"', fragment)[1],
                        "version": re.search(r"const version='(.*?)'", fragment)[1],
                        "mode": "independent", "scope": "answer", "index": 0, "answers": [0]}
            for chosen in (False, True):
                snapshot["picked"] = [chosen]
                brief = run("review.py", snapshot, source)
                self.assertEqual(brief.returncode, 0, brief.stderr)
                item, = json.loads(brief.stdout)
                self.assertEqual(item.get("selection"), "Notify" if chosen else None)
                self.assertNotIn("priority", item)
            snapshot["picked"] = [False]
            snapshot["custom"] = ["Draft only"]
            item, = json.loads(run("review.py", snapshot, source).stdout)
            self.assertEqual(item["preview"], "Draft only")
            self.assertNotIn("selection", item)
            restored = Path(directory) / "review.html"
            result = run("render.py", {"request": snapshot, "findings": ["risk", "alternative", "assessment"]},
                         restored, source)
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = json.loads(re.search(r"(?m)^const questions=(.*);$", restored.read_text())[1])
            self.assertEqual(saved[0][3]["comparison"], fit)
            # The reviewer sees only the requested preview. Navigation and an
            # unfinished draft must not change what a round reports as chosen.
            snapshot.update(answers=[1], picked=[True], custom=[""], view={
                "preview": [2], "drafts": ["  <draft> & notes  "], "skipped": [False],
                "writing": False, "docsOpen": True})
            item, = json.loads(run("review.py", snapshot, source).stdout)
            self.assertEqual(item["preview"], "Escalate")
            self.assertNotIn("selection", item)
            snapshot["scope"] = "round"
            item, = json.loads(run("review.py", snapshot, source).stdout)
            self.assertEqual(item["selection"], "Wait")
            self.assertNotIn("draft>", str(item))
            snapshot["scope"] = "answer"
            snapshot["view"].update(preview=[-1], writing=True)
            item, = json.loads(run("review.py", snapshot, source).stdout)
            self.assertEqual(item["preview"], "<draft> & notes")
            back = Path(directory) / "returned.html"
            result = run("render.py", {"request": snapshot, "findings": ["risk", "alternative", "assessment"]},
                         back, source)
            self.assertEqual(result.returncode, 0, result.stderr)
            state = json.loads(re.search(r"(?m)^const review=(.*);$", back.read_text())[1])
            self.assertEqual(state["answers"], [1])
            self.assertEqual(state["picked"], [True])
            self.assertEqual(state["view"]["drafts"], ["  &lt;draft&gt; &amp; notes  "])
            snapshot["view"]["preview"] = [3]
            self.assertNotEqual(run("review.py", snapshot, source).returncode, 0)
            snapshot["view"]["preview"] = [2]
            snapshot["version"] = "stale"
            self.assertNotEqual(run("review.py", snapshot, source).returncode, 0)
            fit["options"].pop()
            self.assertNotEqual(run("render.py", [row], Path(directory) / "incomplete.html").returncode, 0)

    def test_resumed_verification_first_interface(self):
        skills = PLUGINS / "skill-craft/skills"
        for name in ("shape-and-ship", "question-cards"):
            guide = (skills / name / "SKILL.md").read_text()
            self.assertIn("scripts/route.py", guide)
            self.assertIn("shortAnswer", guide)
            self.assertNotIn("Use text for routine questions", guide)
        cards = skills / "question-cards"
        prompt = "Which existing provider has included capacity?"
        fact = {"shortAnswer": prompt, "evidence": "No allowance in <billing> & access is limited",
                "impact": "The live check needs included capacity."}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "round.html"

            def first(payload, *flags):
                return subprocess.run([sys.executable, "-B", str(cards / "scripts/route.py"),
                                       *flags, str(path)], input=json.dumps(payload),
                                      capture_output=True, text=True, check=True).stdout

            for kind in ("settled", "delegated", "action"):
                result = first({"resolution": kind, "basis": "Verified target"}, "--unavailable")
                self.assertIn("action notice" if kind == "action" else "Continue without asking", result)
                self.assertFalse(path.exists())
            for flag, expected in [("--answered", "Already answered"), ("--text", "Use chat"),
                                   ("--unavailable", "Disclose that inline cards are unavailable")]:
                self.assertTrue(first(fact, flag).startswith(expected))
                self.assertFalse(path.exists())
            self.assertTrue(first(fact).startswith("visualize"))
            page = path.read_text()
            self.assertIn(prompt, page)
            self.assertIn("&lt;billing&gt; &amp; access", page)
            self.assertIn(fact["impact"], page)
            self.assertEqual(page.count("<textarea"), 1)
            self.assertNotIn("weights", page)
            self.assertNotIn("recommendation", page)
            self.assertIn("Disclose that inline rendering failed", first(fact))
            self.assertEqual(path.read_text(), page)
            subprocess.run(["node", "-e", r"""
const assert=require('node:assert/strict'),vm=require('node:vm');
const src=require('node:fs').readFileSync(process.argv[1],'utf8').split('<script>')[1].split('</script>')[0];
let calls=[],saved,timer,restoreGlobals;
function mount(result){
 const textarea={value:''},button={},span={},label={textContent:'Which existing provider has included capacity?'};
 const root={id:'qc-test',querySelector:k=>({textarea,button,span,label})[k]};
 vm.runInNewContext(src,{document:{getElementById:()=>root}, TextEncoder,
   setTimeout:(fn,delay)=>{assert.equal(delay,2250);return timer=fn},clearTimeout:()=>timer=null,
   setInterval:()=>1,clearInterval(){},window:{addEventListener:(event,fn)=>restoreGlobals=fn,openai:{widgetState:saved,
   setWidgetState:s=>saved={privateContent:s.privateContent,modelContent:s.modelContent},sendFollowUpMessage:async m=>{calls.push(m.prompt);return result}}}});
 return {textarea,button}
}
(async()=>{
 const {textarea,button}=mount(false);
 for(const v of [' ', 'x'.repeat(2001)]){textarea.value=v;textarea.oninput();assert.ok(button.disabled)}
 textarea.value='Provider A';textarea.oninput();assert.equal(calls.length,0);
 button.onclick();button.onclick();assert.equal(timer,null);assert.equal(calls.length,0);
 button.onclick();await timer();assert.equal(calls.length,1);assert.equal(button.disabled,false);
 assert.match(calls[0],/Factual answer — "Provider A"/);assert.doesNotMatch(calls[0],/approve|implement/i);
 const retry=mount(undefined);assert.equal(retry.textarea.value,'Provider A');
 retry.button.onclick();await timer();retry.button.onclick();
 assert.equal(calls.length,2);assert.ok(mount().button.disabled);
 assert.equal(saved.modelContent,null);assert.equal(saved.privateContent.locked,true);
 const receipt=saved;saved=null;const late=mount();
 late.textarea.value='new draft';
 for(let i=0;i<receipt.privateContent.revision;i++)late.textarea.oninput();
 late.button.onclick();assert.ok(timer);
 restoreGlobals({detail:{globals:{widgetState:receipt}}});
 assert.equal(timer,null);assert.equal(late.textarea.value,'Provider A');assert.ok(late.textarea.readOnly);
 restoreGlobals({detail:{globals:{widgetState:{privateContent:{...receipt.privateContent,locked:false,revision:999}}}}});
 assert.ok(late.button.disabled);
})().catch(e=>{console.error(e);process.exitCode=1});
""", str(path)], check=True)
            path.unlink()
            for bad in ({"shortAnswer": prompt}, dict(fact, shortAnswer=" "), dict(fact, approval=True),
                        dict(fact, evidence=" "), dict(fact, impact=""), dict(fact, questions=[]),
                        dict(fact, autoSubmit=True), {"resolution": "settled", "basis": " "},
                        {"schemaVersion": 1, "questions": []}):
                for flags in ([], ["--unavailable"], ["--text"]):
                    with self.assertRaises(subprocess.CalledProcessError) as caught:
                        first(bad, *flags)
                    self.assertIn("Repair the assessment", caught.exception.stderr)
                    self.assertFalse(path.exists())
            subprocess.run([sys.executable, "-B", str(cards / "scripts/render.py"), str(path)],
                           input=json.dumps({"shortAnswer": prompt}), text=True, capture_output=True, check=True)
            self.assertIn(prompt, path.read_text())
            path.unlink()
            guide = (cards / "SKILL.md").read_text()
            decision = json.loads(guide.split("question-cards-round-one.html\" <<'JSON'\n")[1].split("\nJSON")[0])
            meta = decision["questions"][0][3]
            original = meta["handling"]
            for kind in ("decide", "disclose"):
                meta["handling"] = kind
                self.assertIn("without requesting a reply", first(decision, "--unavailable"))
                self.assertFalse(path.exists())
            meta["handling"] = original
            self.assertTrue(first(decision, "--skill", "question-cards").startswith("visualize"))
            self.assertIn('const binding="question-cards"', path.read_text())
            self.assertIn("const questions=", path.read_text())

    def test_question_cards_single_use_handoff(self):
        # Exercise the generated script and its actual event handlers with a
        # minimal host. Hold the prompt open to exercise same-turn reentry.
        renderer = PLUGINS / "skill-craft/skills/question-cards/scripts/render.py"
        options = [[label] + ["detail"] * 6 for label in ("Keep owner", "Reassign")]
        row = ["Case", "Who follows up?", options, {"handling": "decide", "basis": "Continuity"}]
        probe = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const script = require('node:fs').readFileSync(process.argv[1], 'utf8').split('<script>')[1].split('</script>')[0];
const tick = () => new Promise(resolve => setImmediate(resolve));
let calls = 0, ack, saved, prompt;
function mount(widgetState) {
  const app = {
    addEventListener(){},
    querySelector(){ return {insertAdjacentHTML: (_, html) => app.innerHTML += html} }
  };
  const root = {id: 'fixture', style: {setProperty(){}}, querySelector: id => id === '#app' ? app : {}};
  const document = {hidden:false,hasFocus:()=>true,addEventListener(){}, getElementById: () => root,
    createElement: () => ({get value(){return this.innerHTML}})};
  const window = {addEventListener(){}, openai: {widgetState,
    setWidgetState: async state => {saved = state},
    sendFollowUpMessage: message => {prompt = message.prompt; calls++; return new Promise(resolve => {ack = resolve})}
  }};
  let now=0, pending;
  vm.runInNewContext(script, {document, window, TextEncoder, navigator:{userActivation:{isActive:true}},
    performance:{now:()=>now},setTimeout:fn=>(pending=fn),clearTimeout:()=>{pending=null}});
  app.expire=()=>{now+=2250;pending?.()};
  return app;
}
const click = (app, act) => app.onclick({target: {closest: () => ({dataset: {act}})}});
function readOnly(app) {
  assert.match(app.innerHTML, /Keep owner/);
  assert.doesNotMatch(app.innerHTML, /<(button|input|select|textarea|summary)\b/);
}
(async () => {
  const app = mount();
  assert.equal(calls, 0);
  click(app, 'continue');
  click(app, 'continue');
  assert.equal(calls, 0);
  app.expire();
  readOnly(app);
  assert.equal(calls, 1);
  assert.doesNotMatch(prompt, /Keep owner|Reassign|answerLetters|agentDecisions/);
  ack({cancelled: true});
  await tick();
  assert.match(app.innerHTML, /data-act=continue/);
  click(app, 'continue');
  app.expire();
  ack();
  await tick();
  readOnly(app);
  assert.equal(saved.modelContent.confirmed.length, 0);
  const restored = mount(saved);
  click(restored, 'edit');
  click(restored, 'continue');
  restored.expire();
  readOnly(restored);
  assert.equal(calls, 2);

  // A submitted correction carries the entire instruction, even after restore.
  // JS and Python must count Unicode code points consistently.
  const instruction = '😀'.repeat(1001) + '\nImplement locally. Do not publish.';
  const correction = JSON.parse(JSON.stringify(saved));
  Object.assign(correction.privateContent, {locked:false, picked:[true], custom:[instruction]});
  const changed = mount(correction);
  click(changed, 'continue');
  changed.expire();
  assert.equal(calls, 3);
  assert.ok(prompt.includes(instruction));
  assert.ok(prompt.includes('Who follows up?'));
  assert.ok(prompt.includes(correction.privateContent.round));
  assert.doesNotMatch(prompt, /Keep owner|Reassign|agentDecisions|answerLetters|grant no additional authority/);
  ack(true);
  await tick();
  assert.equal(saved.modelContent.corrections[0], 0);
})().catch(e => {console.error(e);process.exitCode = 1});
"""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "decisions.html"
            subprocess.run([sys.executable, "-B", renderer, source], input=json.dumps([row]),
                           text=True, capture_output=True, check=True)
            result = subprocess.run(["node", "-e", probe, source], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_question_cards_last_choice_and_cancelable_finish(self):
        renderer = PLUGINS / "skill-craft/skills/question-cards/scripts/render.py"
        row = ["Case", "Who follows up?", [[name] + ["detail"] * 6 for name in ("Keep", "Reassign")]]
        # Advance a deterministic clock in the generated card. No real chat requests.
        probe = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const script = require('node:fs').readFileSync(process.argv[1], 'utf8').split('<script>')[1].split('</script>')[0];
function round(active=true) {
  const calls = [], timers = new Map();
  let now = 0, id = 0;
  const listeners = {};
  const field = {value:'', matches:selector=>selector.split(',').includes('.draft'), focus(){}};
  const listen = (name,fn) => {listeners[name]=fn};
  const app = {
    addEventListener:listen,
    querySelector(selector){
      if(selector==='.draft') return field;
      if(selector==='.option.chosen') return null;
      return {dataset:{},classList:{remove(){}},remove(){},removeAttribute(){},scrollIntoView(){},
        insertAdjacentHTML: (_, html) => app.innerHTML += html};
    }
  };
  const root = {id: 'round', style: {setProperty(){}}, querySelector: id => id === '#app' ? app : {}};
  const document = {hidden:false, hasFocus:()=>true, addEventListener:listen, getElementById: () => root,
    createElement: () => ({get value(){return this.innerHTML}})};
  const window = {addEventListener(){}, openai: {setWidgetState:async()=>true,
    sendFollowUpMessage: message => {calls.push(message.prompt)}}};
  const navigator = {userActivation: {isActive:active}};
  const advance = ms => {
    now += ms;
    for(const [key, callback] of [...timers]){ timers.delete(key); callback() }
  };
  vm.runInNewContext(script, {document,window,navigator,TextEncoder,performance:{now:()=>now},
    setTimeout:fn=>{timers.set(++id,fn);return id},clearTimeout:id=>timers.delete(id)});
  const click = act => app.onclick({isTrusted:true, target:{closest:()=>({dataset:{act}})}});
  return {app,click,advance,calls,navigator,listeners,field};
}
const direct=round();
direct.click('next');direct.click('next');
direct.advance(1500);
direct.click('next'); // Repeated Enter must neither bypass nor restart the delay.
direct.advance(749);
assert.equal(direct.calls.length,0);
direct.advance(1);
assert.equal(direct.calls.length,1);
for(const action of ['go0','pick1','cancel','blur','touchmove','hold']){
  const attempt=round();
  attempt.click('next');attempt.click('next');
  attempt.advance(2200);
  if(action==='hold') attempt.listeners.pointerdown({target:{closest:()=>true}});
  else if(attempt.listeners[action]) attempt.listeners[action]();
  else attempt.click(action);
  attempt.advance(2500);
  assert.equal(attempt.calls.length,0,action);
}
const expired=round();
expired.click('next');expired.click('next');
expired.navigator.userActivation.isActive=false;
expired.advance(2250);
assert.equal(expired.calls.length,0);
assert.match(expired.app.innerHTML,/<textarea readonly/);
const partial=round();
partial.click('go1');partial.click('next');
partial.advance(2250);
assert.equal(partial.calls.length,0);
partial.click('continue');partial.click('cancel');
partial.advance(2250);
assert.equal(partial.calls.length,0);
partial.click('continue');partial.advance(2250);
assert.equal(partial.calls.length,1);
const timed=round();
assert.match(timed.app.innerHTML,/Only the backup is on duty/);
assert.match(timed.app.innerHTML,/<textarea/);
assert.match(timed.app.innerHTML,/<details class=metaDrawer >/);
assert.doesNotMatch(timed.app.innerHTML,/<details class=metaDrawer open/);
const drawerChunk=(timed.app.innerHTML.match(/<details[\s\S]*?<\/details>/)||[''])[0];
assert.doesNotMatch(drawerChunk,/<b>(Pro|Con|Outcome|Insight|Reconsider if)<\/b>|class=record/);
assert.equal(timed.calls.length,0);
timed.click('pick0');
timed.advance(2500);
assert.equal(timed.calls.length,0);
timed.click('next');
timed.click('pick1');
if (process.argv[2] === 'manual') {
  timed.advance(2250);
  assert.equal(timed.calls.length,0);
  timed.click('next');
  timed.advance(2249);
  assert.equal(timed.calls.length,0);
  timed.advance(1);
  assert.equal(timed.calls.length,1);
  process.exit(0);
}
timed.advance(2249);
assert.equal(timed.calls.length,0);
timed.advance(1);
assert.equal(timed.calls.length,1);
assert.match(timed.calls[0], /Reassign/);
assert.doesNotMatch(timed.app.innerHTML, /<button/);
for(const event of ['wheel','focusin']){
  const editing=round();
  editing.click('next'); editing.click('pick1');
  editing.listeners[event]({target:editing.field});
  editing.advance(2300);
  assert.equal(editing.calls.length,0,event);
  editing.click('next');
  editing.advance(2250);
  assert.match(editing.calls[0], /Reassign/);
}
const draft=round();
draft.field.value='Ask the shift lead';
draft.app.oninput({target:draft.field});
draft.click('view1');
assert.match(draft.app.innerHTML,/Ask the shift lead/);
draft.click('type');
draft.click('next');draft.click('next');
draft.advance(2250);
assert.match(draft.calls[0],/Ask the shift lead/);
for(const action of ['next','cancel','pick0','expire']){
  const fresh=round();
  fresh.click('next'); fresh.click('pick1');
  if(action==='expire') fresh.navigator.userActivation.isActive=false;
  else fresh.click(action);
  fresh.advance(2249);
  assert.equal(fresh.calls.length,0);
  fresh.advance(1);
  assert.equal(fresh.calls.length,action==='next'?1:0);
  fresh.navigator.userActivation.isActive=true;
  fresh.click('next');
  fresh.advance(2250);
  assert.equal(fresh.calls.length,1);
}
"""
        with tempfile.TemporaryDirectory() as directory:
            for mode, flag in (("timed", True), ("manual", False), ("invalid", "yes")):
                source = Path(directory) / (mode + ".html")
                brief = {"goal": "Triage", "plan": "Assign", "autoSubmit": flag}
                result = subprocess.run([sys.executable, "-B", renderer, source],
                                        input=json.dumps({"brief": brief, "questions": [row, row],
                                                          "comparisons": [[1, "Only the backup is on duty"]] * 2}),
                                        text=True, capture_output=True)
                if mode == "invalid":
                    self.assertNotEqual(result.returncode, 0)
                    continue
                self.assertEqual(result.returncode, 0, result.stderr)
                result = subprocess.run(["node", "-e", probe, source, mode], text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_question_cards_recommendation_weights(self):
        scripts = PLUGINS / "skill-craft/skills/question-cards/scripts"

        def run(script, data, *args):
            return subprocess.run([sys.executable, "-B", scripts / script, *args],
                                  input=json.dumps(data), capture_output=True, text=True)

        options = [[name] + ["detail"] * 6 for name in ("Keep", "Queue", "Escalate")]
        comparison = {"strength": "Clear", "priority": "Ownership", "confidence": "Low",
                      "evidence": "Shift unknown", "options": [["Strong", "on duty"]] * 3}
        meta = {"basis": "Continuity", "comparison": comparison, "handling": "ask", "weights": [100, 0, 0]}
        row = ["Case", "Who follows up?", options, meta]
        legacy = ["Next", "What next?", options, {"basis": "Weights 90/5/5 · Old prose", "handling": "decide"}]
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "original.html"
            result = run("render.py", [row, legacy], source)
            self.assertEqual(result.returncode, 0, result.stderr)
            html = source.read_text()
            request = {"round": re.search(r'id="(qc-[a-f0-9]+)"', html)[1],
                       "version": re.search(r"const version='(.*?)'", html)[1],
                       "mode": "independent", "scope": "answer", "index": 0,
                       "answers": [0, 0], "picked": [False, False]}
            brief = run("review.py", request, source)
            self.assertEqual(brief.returncode, 0, brief.stderr)
            item, = json.loads(brief.stdout)
            self.assertEqual(item["handling"], "ask")
            self.assertEqual(item["preview"], "Keep")
            for key in ("selection", "comparison", "weights", "basis"):
                self.assertNotIn(key, item)
            returned = folder / "returned.html"
            result = run("render.py", {"request": request, "findings": ["risk", "alternative", "verdict"],
                                       "afterReview": 1}, returned, source)
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = json.loads(re.search(r"(?m)^const questions=(.*);$", returned.read_text())[1])
            self.assertEqual(saved, [row, legacy])
            unsigned = dict(request)
            del unsigned["version"]
            self.assertNotEqual(run("review.py", unsigned, source).returncode, 0)
            source.write_text(html.replace("[100, 0, 0]", "[90, 5, 5]"))
            self.assertNotEqual(run("review.py", request, source).returncode, 0)
            source.write_text(re.sub(r"(?m)^const version=.*;$", "", html))
            for snapshot in (request, unsigned):
                self.assertNotEqual(run("review.py", snapshot, source).returncode, 0)
            historical = folder / "historical.html"
            self.assertEqual(run("render.py", [legacy, legacy], historical).returncode, 0)
            old = historical.read_text()
            historical.write_text(re.sub(r"(?m)^const version=.*;$", "", old))
            unsigned["round"] = re.search(r'id="(qc-[a-f0-9]+)"', old)[1]
            self.assertEqual(run("review.py", unsigned, historical).returncode, 0)

            for index, weights in enumerate(([50, 50], [100, 1, -1], [90, 5, 4], [50, 49, True],
                                             [45, 50, 5], [50, 50, 0], [60.0, 30, 10], None)):
                with self.subTest(weights=weights):
                    meta["weights"] = weights
                    dest = folder / f"bad-{index}.html"
                    self.assertNotEqual(run("render.py", [row], dest).returncode, 0)
                    self.assertFalse(dest.exists())
            comparison["strength"] = "Tie"
            meta["weights"] = [55, 40, 5]
            self.assertNotEqual(run("render.py", [row], folder / "false-tie.html").returncode, 0)
            for i, split in enumerate(([45, 45, 10], [34, 33, 33])):
                meta["weights"] = split
                self.assertEqual(run("render.py", [row], folder / f"tie-{i}.html").returncode, 0)

    def test_question_cards_schema_version_2_cli(self):
        scripts = PLUGINS / "skill-craft/skills/question-cards/scripts"

        def run(script, data, *args):
            return subprocess.run([sys.executable, "-B", scripts / script, *args],
                                  input=json.dumps(data), capture_output=True, text=True)

        options = [[name] + ["detail"] * 6 for name in ("Strict", "Permissive")]
        v2_payload = {
            "schemaVersion": 2,
            "brief": {
                "mode": "grill-with-docs",
                "goal": "Validate & preserve <schema>",
                "plan": "Enforce strict v2 on new rounds.",
                "term": "Schema & <v2>",
                "definition": "Strict & explicit round contract.",
            },
            "questions": [
                [
                    "Schema",
                    "Enforce v2 on new rounds?",
                    options,
                    {
                        "handling": "ask",
                        "basis": "Catches omitted metadata early.",
                        "weights": [75, 25],
                        "comparison": {
                            "strength": "Clear",
                            "priority": "Contract clarity",
                            "confidence": "High",
                            "evidence": "Observed drift.",
                            "options": [["Strong", "new rounds"], ["Conditional", "legacy callers"]],
                        },
                    },
                ]
            ],
            "comparisons": [[1, "Permissive skips required fields."]],
        }
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            legacy_row = ["Topic", "Old?", options]
            # --strict and explicit schemaVersion: 2 reject legacy 3-field rows
            self.assertNotEqual(run("render.py", [legacy_row], "--strict", folder / "bad-strict.html").returncode, 0)
            self.assertNotEqual(run("render.py", {"schemaVersion": 2, "brief": v2_payload["brief"], "questions": [legacy_row], "comparisons": [[1, "c"]]}, folder / "bad-v2.html").returncode, 0)
            # Valid v2 payload emits const schemaVersion=2; without altering version hash
            orig = folder / "v2-orig.html"
            res = run("render.py", v2_payload, orig)
            self.assertEqual(res.returncode, 0, res.stderr)
            orig_html = orig.read_text(encoding="utf-8")
            self.assertIn("const schemaVersion=2;", orig_html)
            rid = re.search(r'<div id="(qc-[0-9a-f]{12})">', orig_html)[1]
            ver = re.search(r"^const version='([a-f0-9]{64})';$", orig_html, re.M)[1]
            # review.py verifies v2 fragment identically
            req = {"round": rid, "version": ver, "mode": "independent", "scope": "answer", "index": 0, "answers": [0], "picked": [False]}
            brief_res = run("review.py", req, orig)
            self.assertEqual(brief_res.returncode, 0, brief_res.stderr)
            # render.py review-return preserves schemaVersion=2 and original comparisons without double-escaping
            ret = folder / "v2-ret.html"
            ret_res = run(
                "render.py",
                {"request": req, "actualRoute": "independent", "reviewerRef": "judge-01", "findings": ["Obj", "Alt", "Assess"]},
                ret,
                orig,
            )
            self.assertEqual(ret_res.returncode, 0, ret_res.stderr)
            ret_html = ret.read_text(encoding="utf-8")
            self.assertIn("const schemaVersion=2;", ret_html)
            self.assertNotIn("&amp;amp;", ret_html)
            self.assertNotIn("&amp;lt;", ret_html)

    def test_question_cards_antigravity_host_bridge_ux(self):
        cards_html = (PLUGINS / "skill-craft/skills/question-cards/assets/cards.html").read_text(encoding="utf-8")
        # Build a standalone Antigravity HTML snippet with placeholder declarations matching question_cards_mcp.py.
        script = re.search(r"<script>\n(.*?)\n</script>", cards_html, re.S)[1]
        for token, val in (
            ("__QUESTIONS__", "[]"),
            ("__BRIEF__", "null"),
            ("__VERSION__", "0" * 64),
            ("__REVIEW__", "null"),
            ("__BINDING__", '""'),
            ("__COMPARISONS__", "[]"),
            ("__SHOW_COMPARISON__", "false"),
        ):
            script = script.replace(token, val)
        probe = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const script = process.argv[1];
const decodeEntity = s => String(s).replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&#x27;/g,"'").replace(/&amp;/g,'&');
function makeHarness(autoSubmit, initialLoadState = null, { autoMount = true } = {}) {
  let timers = [], now = 0, onRoundCb = null, onErrorCb = null;
  const calls = { send: [], attach: [], save: [], load: 0 };
  const docListeners = new Map(), winListeners = new Map();
  const makeEl = (tag = '') => ({
    tag, id: tag === 'root' ? 'bb-interview' : '', innerHTML: '', textContent: '', value: '', inert: false, disabled: false,
    className: '', dataset: {}, style: { setProperty() {} },
    children: [],
    classList: { remove() {}, add() {} },
    setAttribute() {}, remove() {},
    append(...nodes) { this.children.push(...nodes); },
    focus() {}, blur() {}, select() {}, scrollIntoView() {},
    addEventListener() {},
    matches: () => false,
    closest: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
    insertAdjacentHTML(_where, html) { this.innerHTML += html; },
  });
  const app = makeEl('app');
  const hints = makeEl('hints');
  const say = makeEl('say');
  const root = makeEl('root');
  root.querySelector = sel => ({ '#app': app, '#hints': hints, '#say': say, '#seconds': makeEl('sec') }[sel] || null);
  const timerEl = makeEl('timer');
  const sendNowEl = makeEl('sendNow');
  let sendNowRemoved = false;
  sendNowEl.remove = () => { sendNowRemoved = true; };
  let draftBoxEl = null;
  app.querySelector = sel => {
    if (sel === '.notice') return makeEl('notice');
    if (sel === '[data-act=sendNow]') return sendNowEl;
    if (sel === '.timer') return timerEl;
    if (sel === '.keys') return makeEl('keys');
    if (sel === '.cue') return makeEl('cue');
    if (sel === '.draft') return draftBoxEl;
    if (sel === '[data-act=attach]') return makeEl('attach');
    if (sel === '[data-act=answer]') return makeEl('answer');
    if (sel === '.actions') return makeEl('actions');
    if (sel === 'footer') {
      const f = makeEl('footer');
      f.insertAdjacentHTML = (_w, html) => { app.innerHTML += html; };
      return f;
    }
    return null;
  };
  let nextSaveResp = { ok: true };
  let nextSaveFn = null;
  let nextSendResp = { _meta: { 'com.google.antigravity/message': { conversationId: 'conv-42' } } };
  let nextSendFn = null;
  let nextAttachFn = null;
  let nextLoadFn = null;
  const bridge = {
    onRound: fn => { onRoundCb = fn; },
    onError: fn => { onErrorCb = fn; },
    canSend: () => true,
    canContext: () => true,
    sendMessage: async arg => {
      calls.send.push(arg);
      return nextSendFn ? nextSendFn(arg) : nextSendResp;
    },
    attachContext: async arg => {
      calls.attach.push(arg);
      return nextAttachFn ? nextAttachFn(arg) : { ok: true };
    },
    saveState: async (rid, st, opts) => {
      calls.save.push({ rid, st, opts });
      return nextSaveFn ? nextSaveFn(rid, st, opts) : nextSaveResp;
    },
    loadState: async () => {
      calls.load += 1;
      return nextLoadFn ? nextLoadFn() : (initialLoadState || { found: false, state: null });
    },
  };
  const ctx = {
    document: {
      hidden: false,
      hasFocus: () => true,
      getElementById: () => root,
      createElement: tag => {
        const el = makeEl(tag || 'tmp');
        if (tag === 'textarea') {
          let raw = '';
          Object.defineProperty(el, 'innerHTML', { set(v) { raw = v; }, get() { return raw; } });
          Object.defineProperty(el, 'value', { set(v) { raw = v; }, get() { return decodeEntity(raw); } });
        }
        return el;
      },
      addEventListener: (k, fn, opts) => { (docListeners.get(k) || docListeners.set(k, []).get(k)).push(e => { if (!opts?.signal?.aborted) fn(e); }); },
    },
    window: {
      __qcHostBridge: bridge,
      addEventListener: (k, fn, opts) => { (winListeners.get(k) || winListeners.set(k, []).get(k)).push(e => { if (!opts?.signal?.aborted) fn(e); }); },
    },
    navigator: { userActivation: { isActive: false } },
    performance: { now: () => now },
    TextEncoder,
    AbortController,
    setTimeout: (fn, ms) => { const t = { fn, at: now + ms, dead: false }; timers.push(t); return t; },
    clearTimeout: t => { if (t) t.dead = true; },
  };
  vm.runInNewContext(script, ctx);
  const payload = {
    roundId: 'qc-aabbccddeeff',
    version: 'a'.repeat(64),
    brief: { mode: 'standard', autoSubmit, goal: 'Pick &amp; ship', plan: 'Test' },
    questions: [[
      'Mode', 'Use &lt;inline&gt; or pane?',
      [
        ['Zebra &amp; Fast', 't', 'p', 'c', 'e', 'i', 'r'],
        ['Alpha &lt;Safe&gt;', 't', 'p', 'c', 'e', 'i', 'r'],
      ],
      { handling: 'ask', basis: 'Fast' },
    ]],
    comparisons: [[1, 'Safer']],
    showComparison: false,
    review: null,
    binding: '',
  };
  if (autoMount) onRoundCb(payload);
  return {
    app, hints, root, calls, timerEl,
    mount: p => onRoundCb(p),
    fireError: msg => onErrorCb && onErrorCb(msg),
    setDraftBox: el => { draftBoxEl = el; },
    isSendNowRemoved: () => sendNowRemoved,
    setNextSaveResp: v => { nextSaveResp = v; },
    setNextSaveFn: fn => { nextSaveFn = fn; },
    setNextSendResp: v => { nextSendResp = v; },
    setNextSendFn: fn => { nextSendFn = fn; },
    setNextAttachFn: fn => { nextAttachFn = fn; },
    setNextLoadFn: fn => { nextLoadFn = fn; },
    click: act => app.onclick({ target: { closest: () => ({ dataset: { act }, disabled: false }) } }),
    fireWin: k => (winListeners.get(k) || []).forEach(fn => fn({})),
    fireDoc: (k, e = {}) => (docListeners.get(k) || []).forEach(fn => fn(e)),
    flush: async () => { for (let i = 0; i < 60; i++) await Promise.resolve(); },
    advance: ms => {
      const end = now + ms;
      while (true) {
        const ready = timers.filter(t => !t.dead && t.at <= end).sort((a, b) => a.at - b.at)[0];
        if (!ready) break;
        ready.dead = true; now = ready.at; ready.fn();
      }
      now = end;
    },
  };
}
(async () => {
  // 1. Explicit Finish sends immediately (no 2.25s wait) even with autoSubmit=false.
  const h1 = makeHarness(false);
  await h1.flush();
  h1.click('pick0');
  h1.click('next');
  await h1.flush();
  assert.equal(h1.calls.send.length, 1, 'explicit Finish must send immediately on Antigravity');
  assert.equal(h1.root.id, 'bb-interview', 'root.id must stay bb-interview for CSS');
  assert.match(h1.calls.send[0].text, /qc-aabbccddeeff/);

  // 2. autoSubmit=true shows Send now + Cancel send; blur restores Finish via inspect().
  const h2 = makeHarness(true);
  await h2.flush();
  h2.click('pick0');
  assert.match(h2.app.innerHTML, /data-act=sendNow/);
  assert.match(h2.app.innerHTML, /Cancel send/);
  h2.fireWin('blur');
  assert.equal(h2.isSendNowRemoved(), true, 'blur must remove Send now via inspect()');
  assert.equal(h2.timerEl.textContent, 'Finish', 'blur must restore Finish button');
  h2.advance(3000);
  await h2.flush();
  assert.equal(h2.calls.send.length, 0, 'cancelled countdown must not send');

  // 3. Send now sends immediately during autoSubmit countdown.
  const h3 = makeHarness(true);
  await h3.flush();
  h3.click('pick0');
  h3.click('sendNow');
  await h3.flush();
  assert.equal(h3.calls.send.length, 1, 'Send now must send immediately');

  // 4. Summary Attach as context pill does NOT lock the card.
  const h4 = makeHarness(false);
  await h4.flush();
  h4.click('summary');
  await h4.flush();
  assert.match(h4.app.innerHTML, /data-act=attach/);
  h4.click('attach');
  await h4.flush();
  assert.equal(h4.calls.attach.length, 1);
  assert.doesNotMatch(h4.app.innerHTML, /Read only/);

  // 5. Stale saveState reconciles via restore() to locked receipt.
  const h5 = makeHarness(false);
  await h5.flush();
  h5.setNextSaveResp({
    ok: false, stale: true,
    state: {
      privateContent: {
        round: 'qc-aabbccddeeff', version: 'a'.repeat(64), revision: 9,
        locked: true, done: true, editing: false, returnTo: 0, returnDone: false,
        q: 0, answers: [1], picked: [true], custom: [''],
      },
    },
  });
  h5.click('pick0');
  await h5.flush();
  assert.match(h5.app.innerHTML, /Answers · Read only/);

  // 6. Independent challenge builds self-contained neutral brief (decoded, sorted, no Snapshot) with target:"new".
  const h6 = makeHarness(false);
  await h6.flush();
  h6.app.onchange({ target: { matches: s => s === '.fresh', checked: true } });
  h6.click('answer');
  await h6.flush();
  assert.equal(h6.calls.send.length, 1);
  const sent = h6.calls.send[0];
  assert.equal(JSON.stringify(sent.meta), JSON.stringify({ 'com.google.antigravity/message': { target: 'new' } }));
  assert.doesNotMatch(sent.text, /Snapshot /);
  assert.doesNotMatch(sent.text, /&lt;|&amp;/);
  const parsed = JSON.parse(sent.text.slice(sent.text.indexOf('[')));
  assert.deepEqual(parsed[0].alternatives, ['Alpha <Safe>', 'Zebra & Fast']);
  assert.equal(parsed[0].question, 'Use <inline> or pane?');
  assert.equal(parsed[0].goal, 'Pick & ship');

  // 7. H1: sendMessage {isError:true} rolls back lock with unlockFromRevision and allows subsequent edits.
  const h7 = makeHarness(false);
  await h7.flush();
  h7.click('pick0');
  await h7.flush();
  const revBeforeLock = h7.calls.save.at(-1).st.privateContent.revision;
  h7.setNextSendResp({ isError: true });
  h7.click('next');
  await h7.flush();
  const lockCall = h7.calls.save.at(-2);
  const unlockCall = h7.calls.save.at(-1);
  assert.equal(lockCall.st.privateContent.locked, true);
  assert.equal(lockCall.st.privateContent.revision, revBeforeLock + 1);
  assert.notEqual(unlockCall.st.privateContent.locked, true);
  assert.equal(unlockCall.opts && unlockCall.opts.unlockFromRevision, lockCall.st.privateContent.revision);
  assert.doesNotMatch(h7.app.innerHTML, /Answers · Read only/);
  h7.click('edit');
  h7.click('pick1');
  await h7.flush();
  assert.equal(h7.calls.save.at(-1).st.privateContent.locked, undefined);
  assert.equal(JSON.stringify(h7.calls.save.at(-1).st.privateContent.answers), JSON.stringify([1]));

  // 8. P1-1 race: concurrent locked stale conflict on lock save prevents sending AND prevents unlocking.
  const h8 = makeHarness(false);
  await h8.flush();
  h8.click('pick0');
  await h8.flush();
  h8.setNextSendResp({ isError: true });
  h8.setNextSaveFn(() => ({
    ok: false, stale: true,
    state: {
      privateContent: {
        round: 'qc-aabbccddeeff', version: 'a'.repeat(64), revision: 2,
        locked: true, done: true, editing: false, returnTo: 0, returnDone: false,
        q: 0, answers: [1], picked: [true], custom: [''],
      },
    },
  }));
  const savesBeforeNext = h8.calls.save.length;
  h8.click('next');
  await h8.flush();
  assert.equal(h8.calls.send.length, 0, 'conflicting locked claim must produce zero sends');
  assert.match(h8.app.innerHTML, /Answers · Read only/);
  assert.equal(h8.calls.save.slice(savesBeforeNext).length, 1);
  assert.equal(h8.calls.save.slice(savesBeforeNext)[0].st.privateContent.locked, true);

  // 9. H2: stale conflict at equal revision (1 vs 1) reconciles via restore(..., true).
  const h9 = makeHarness(false);
  await h9.flush();
  h9.setNextSaveResp({
    ok: false, stale: true,
    state: {
      privateContent: {
        round: 'qc-aabbccddeeff', version: 'a'.repeat(64), revision: 1,
        locked: true, done: true, editing: false, returnTo: 0, returnDone: false,
        q: 0, answers: [1], picked: [true], custom: [''],
      },
    },
  });
  h9.click('pick0');
  await h9.flush();
  assert.match(h9.app.innerHTML, /Answers · Read only/);

  // 10. H2: locked stale rev 1 beats local rev 3 via restore(..., true).
  const h10 = makeHarness(false);
  await h10.flush();
  h10.click('view1');
  h10.click('view0');
  await h10.flush();
  assert.ok(h10.calls.save.at(-1).st.privateContent.revision >= 2);
  h10.setNextSaveResp({
    ok: false, stale: true,
    state: {
      privateContent: {
        round: 'qc-aabbccddeeff', version: 'a'.repeat(64), revision: 1,
        locked: true, done: true, editing: false, returnTo: 0, returnDone: false,
        q: 0, answers: [1], picked: [true], custom: [''],
      },
    },
  });
  h10.click('pick0');
  await h10.flush();
  assert.match(h10.app.innerHTML, /Answers · Read only/);

  // 11. M2: buildNeutralReviewBrief mirrors review.py for custom-saved preview and round summary.
  const h11 = makeHarness(false);
  await h11.flush();
  const multiPayload = {
    roundId: 'qc-aabbccddeeff',
    version: 'a'.repeat(64),
    brief: { mode: 'standard', autoSubmit: false, goal: 'Pick &amp; ship', plan: 'Test' },
    questions: [
      ['Mode', 'Q1?', [['Opt A', 't','p','c','e','i','r'], ['Opt B', 't','p','c','e','i','r']], { handling: 'ask', basis: 'b' }],
      ['Unans', 'Q2?', [['One', 't','p','c','e','i','r'], ['Two', 't','p','c','e','i','r']], { handling: 'ask', basis: 'b' }],
      ['Auto', 'Q3?', [['Keep', 't','p','c','e','i','r'], ['Alt', 't','p','c','e','i','r']], { handling: 'decide', basis: 'b' }],
    ],
    comparisons: [],
    showComparison: false,
    review: null,
    binding: '',
  };
  h11.mount(multiPayload);
  await h11.flush();
  h11.app.onchange({ target: { matches: s => s === '.fresh', checked: true } });
  // Confirm custom answer on Q1 via custom input, then preview Opt B (index 1) and challenge answer.
  h11.app.oninput({ target: { matches: s => s === '.draft', value: 'Custom X', selectionStart: 8, selectionEnd: 8 } });
  h11.click('next');
  h11.click('go0');
  h11.click('view1');
  h11.click('answer');
  await h11.flush();
  const ansItems = JSON.parse(h11.calls.send[0].text.slice(h11.calls.send[0].text.indexOf('[')));
  assert.equal(ansItems[0].status, 'unconfirmed preview or draft');
  assert.equal(ansItems[0].preview, 'Opt B');
  assert.equal('selection' in ansItems[0], false);
  // Go to Summary and challenge the whole round.
  h11.click('summary');
  h11.click('round');
  await h11.flush();
  const roundItems = JSON.parse(h11.calls.send[1].text.slice(h11.calls.send[1].text.indexOf('[')));
  assert.equal(roundItems[0].status, 'explicit choice, pending submission');
  assert.equal(roundItems[0].selection, 'Custom X');
  assert.equal(roundItems[1].status, 'unanswered');
  assert.equal('preview' in roundItems[1], false);
  assert.equal(roundItems[2].status, 'decide');
  assert.equal(roundItems[2].preview, 'Keep');

  // 12. L1: mounting a 0-question round over a pending loadState clears app.inert.
  const h12 = makeHarness(false);
  let resolveLoad;
  h12.setNextLoadFn(() => new Promise(r => { resolveLoad = r; }));
  h12.mount(multiPayload);
  assert.equal(h12.app.inert, true, 'loadState in flight must set app.inert=true');
  h12.mount({
    roundId: 'qc-standby', version: '0'.repeat(64),
    brief: { mode: 'standard', goal: 'Standby', plan: 'None' },
    questions: [], comparisons: [], showComparison: false, review: null, binding: '',
  });
  assert.equal(h12.app.inert, false, '0-question round must clear app.inert immediately');
  if (resolveLoad) resolveLoad({ found: false, state: null });

  // 14. Medium-1: document keydown shortcuts (Enter/ArrowDown) cannot bypass app.inert while loadState is in flight.
  const h14 = makeHarness(false);
  await h14.flush();
  let resolveLoad14;
  h14.setNextLoadFn(() => new Promise(r => { resolveLoad14 = r; }));
  h14.mount({
    roundId: 'qc-inert0000001',
    version: 'b'.repeat(64),
    brief: { mode: 'standard', autoSubmit: false, goal: 'Wait', plan: 'Test' },
    questions: [['Mode', 'One?', [['Opt A', 't','p','c','e','i','r'], ['Opt B', 't','p','c','e','i','r']], { handling: 'ask', basis: 'b' }]],
    comparisons: [], showComparison: false, review: null, binding: '',
  });
  assert.equal(h14.app.inert, true, 'loadState in flight must keep app.inert=true');
  const sendsBefore = h14.calls.send.length;
  const savesBefore = h14.calls.save.length;
  h14.fireDoc('keydown', { key: 'Enter', target: {}, preventDefault() {} });
  h14.fireDoc('keydown', { key: 'ArrowDown', target: {}, preventDefault() {} });
  await h14.flush();
  assert.equal(h14.calls.send.length, sendsBefore, 'Enter during loadState must not submit');
  assert.equal(h14.calls.save.length, savesBefore, 'ArrowDown during loadState must not save');
  resolveLoad14({ found: false, state: null });
  await h14.flush();
  assert.equal(h14.app.inert, false, 'resolving loadState must clear app.inert');
  h14.fireDoc('keydown', { key: 'Enter', target: {}, preventDefault() {} });
  await h14.flush();
  assert.equal(h14.calls.send.length, sendsBefore + 1, 'Enter after loadState resolves must submit');

  // 15. P1-1: unresolved lock save produces zero sends; stale unlocked conflict aborts send and restores peer answers.
  const h15 = makeHarness(false);
  await h15.flush();
  h15.click('pick0');
  await h15.flush();
  let resolveLock15;
  h15.setNextSaveFn(() => new Promise(r => { resolveLock15 = r; }));
  h15.click('next');
  await h15.flush();
  assert.equal(h15.calls.send.length, 0, 'unresolved lock save must not send');
  resolveLock15({
    ok: false, stale: true,
    state: {
      privateContent: {
        round: 'qc-aabbccddeeff', version: 'a'.repeat(64), revision: 5,
        locked: false, done: false, editing: false, returnTo: 0, returnDone: false,
        q: 0, answers: [1], picked: [true], custom: [''],
      },
    },
  });
  await h15.flush();
  assert.equal(h15.calls.send.length, 0, 'unlocked stale conflict must not send');
  assert.equal(h15.app.inert, false);
  assert.match(h15.hints.textContent, /Another view updated these choices/);

  // 16. P1-1: storage failure during lock save falls back to copy-to-chat with zero sends.
  const h16 = makeHarness(false);
  await h16.flush();
  h16.click('pick0');
  await h16.flush();
  h16.setNextSaveFn(() => ({ ok: false }));
  h16.click('next');
  await h16.flush();
  assert.equal(h16.calls.send.length, 0, 'declined lock save must not send');
  assert.match(h16.app.innerHTML, /<textarea readonly/);
  assert.match(h16.hints.textContent, /Could not save lock before sending/);

  // 17. P1-1: thrown AbortError stays fail-closed (locked); explicit send error with failed rollback keeps receipt + copy box.
  const h17a = makeHarness(false);
  await h17a.flush();
  h17a.click('pick0');
  await h17a.flush();
  h17a.setNextSendFn(() => { const e = new Error('aborted'); e.name = 'AbortError'; throw e; });
  h17a.click('next');
  await h17a.flush();
  assert.match(h17a.app.innerHTML, /Answers · Read only/);
  assert.match(h17a.app.innerHTML, /Delivery outcome unknown/);

  const h17b = makeHarness(false);
  await h17b.flush();
  h17b.click('pick0');
  await h17b.flush();
  let saveStep17b = 0;
  h17b.setNextSaveFn((_rid, st, opts) => {
    saveStep17b += 1;
    if (saveStep17b === 1) {
      assert.ok(st.privateContent.lockToken, 'lock save must carry attempt lockToken');
      return { ok: true };
    }
    assert.ok(opts && opts.unlockToken, 'rollback save must carry matching unlockToken');
    return { ok: false };
  });
  h17b.setNextSendResp({ isError: true });
  h17b.click('next');
  await h17b.flush();
  assert.match(h17b.app.innerHTML, /Answers · Read only/);
  assert.match(h17b.app.innerHTML, /<textarea readonly/);

  // 18. P1-1: loadState 2s timeout shows clickable recovery screen (blocks Enter), late locked load overrides immediately.
  const h18 = makeHarness(false);
  await h18.flush();
  let resolveLoad18;
  h18.setNextLoadFn(() => new Promise(r => { resolveLoad18 = r; }));
  h18.mount({
    roundId: 'qc-timeout00001', version: 'c'.repeat(64),
    brief: { mode: 'standard', autoSubmit: false, goal: 'Timeout', plan: 'Recover' },
    questions: [['Mode', 'Pick?', [['A', 't','p','c','e','i','r'], ['B', 't','p','c','e','i','r']], { handling: 'ask', basis: 'b' }]],
    comparisons: [], showComparison: false, review: null, binding: '',
  });
  h18.advance(2100);
  await h18.flush();
  assert.equal(h18.app.inert, false, 'recovery buttons must be clickable');
  assert.match(h18.app.innerHTML, /data-act=retryLoad/);
  assert.match(h18.app.innerHTML, /data-act=continueUnverified/);
  h18.fireDoc('keydown', { key: 'Enter', target: {}, preventDefault() {} });
  await h18.flush();
  assert.equal(h18.calls.send.length, 0, 'Enter on load recovery screen must not submit');
  resolveLoad18({
    found: true,
    state: {
      privateContent: {
        round: 'qc-timeout00001', version: 'c'.repeat(64), revision: 4,
        locked: true, done: true, editing: false, returnTo: 0, returnDone: false,
        q: 0, answers: [0], picked: [true], custom: [''],
      },
    },
  });
  await h18.flush();
  assert.match(h18.app.innerHTML, /Answers · Read only/, 'late locked state must lock even after timeout');

  // 18b. B2 regression: late malformed loadState after timeout must NOT disable recovery buttons.
  const h18b = makeHarness(false);
  await h18b.flush();
  let resolveLoad18b;
  h18b.setNextLoadFn(() => new Promise(r => { resolveLoad18b = r; }));
  h18b.mount({
    roundId: 'qc-badlate0001', version: 'd'.repeat(64),
    brief: { mode: 'standard', autoSubmit: false, goal: 'Timeout', plan: 'Recover' },
    questions: [['Mode', 'Pick?', [['A', 't','p','c','e','i','r'], ['B', 't','p','c','e','i','r']], { handling: 'ask', basis: 'b' }]],
    comparisons: [], showComparison: false, review: null, binding: '',
  });
  h18b.advance(2100);
  await h18b.flush();
  assert.match(h18b.app.innerHTML, /data-act=continueUnverified/);
  resolveLoad18b({
    found: true,
    state: {
      privateContent: {
        round: 'qc-badlate0001', version: 'wrong-version', revision: 4, locked: true,
      },
    },
  });
  await h18b.flush();
  assert.match(h18b.app.innerHTML, /data-act=continueUnverified/, 'malformed late state must keep recovery screen');
  h18b.click('continueUnverified');
  await h18b.flush();
  assert.doesNotMatch(h18b.app.innerHTML, /data-act=continueUnverified/, 'continueUnverified must remain clickable after malformed late state');
  assert.match(h18b.hints.textContent, /Saved state was not verified/);

  // 19. P1-1: forced locked state overrides local oversized draft; malformed locked state fails closed to receipt.
  const h19 = makeHarness(false);
  await h19.flush();
  let resolveSave19;
  h19.setNextSaveFn(() => new Promise(r => { resolveSave19 = r; }));
  h19.click('pick0');
  await h19.flush();
  // User now types an oversized local draft while the prior save is still in flight.
  h19.setDraftBox({ value: 'x'.repeat(2100) });
  resolveSave19({
    ok: false, stale: true,
    state: {
      privateContent: {
        round: 'qc-aabbccddeeff', version: 'a'.repeat(64), revision: 9,
        locked: true,
      },
    },
  });
  await h19.flush();
  assert.match(h19.app.innerHTML, /Answers · Read only/, 'malformed forced lock must fail closed even with oversized local draft');

  // 20. P1-3: Attach draft context is non-imperative, invalidates on edit and in-flight race, and warns persistently if invalidation fails.
  const h20 = makeHarness(false);
  await h20.flush();
  h20.click('pick0');
  h20.click('summary');
  await h20.flush();
  h20.click('attach');
  await h20.flush();
  assert.equal(h20.calls.attach.length, 1);
  assert.match(h20.calls.attach[0].text, /\[Draft snapshot — not submitted\]/);
  assert.doesNotMatch(h20.calls.attach[0].text, /Apply (this|these)|start or resume implementation/);
  h20.click('edit');
  h20.click('pick1');
  await h20.flush();
  assert.equal(h20.calls.attach.length, 2, 'editing after attach must invalidate attached draft pill');
  assert.equal(h20.calls.attach[1].label, 'Draft outdated');
  // In-flight attach race + failed invalidation keeps persistent warning across render()
  let resolveAttach20;
  let attachStep20 = 0;
  h20.setNextAttachFn(() => {
    attachStep20 += 1;
    if (attachStep20 === 1) return new Promise(r => { resolveAttach20 = r; });
    return { isError: true };
  });
  h20.click('summary');
  await h20.flush();
  h20.click('attach');
  h20.click('edit');
  h20.click('pick0');
  resolveAttach20({ ok: true });
  await h20.flush();
  assert.match(h20.hints.textContent, /outdated and could not be cleared/);

  // 21. P2-2: onError renders sanitized bridge error via textContent (no raw HTML injection).
  const h21 = makeHarness(false, null, { autoMount: false });
  const initialHtml21 = h21.app.innerHTML;
  h21.fireError('<img onerror=alert(1)> connect failed');
  const renderedTexts = JSON.stringify(h21.app.children);
  assert.match(renderedTexts, /Could not load Question Cards/);
  assert.match(renderedTexts, /connect failed/);
  assert.equal(h21.app.innerHTML, initialHtml21, 'bridge error UI must not assign innerHTML');
})().catch(err => { console.error(err); process.exit(1); });
"""
        res = subprocess.run(["node", "-e", probe, script], text=True, capture_output=True)
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)

        # 13. M3 + P2-2: Bridge ENTRY_SOURCE buffers tool results, errors (pre/post listener), loadState errors, and unlockToken.
        bridge_src = (ROOT / "scripts" / "build-question-cards-bridge.mjs").read_text(encoding="utf-8")
        entry_match = re.search(r"const ENTRY_SOURCE = `([\s\S]*?)`;", bridge_src)
        self.assertIsNotNone(entry_match, "ENTRY_SOURCE not found in build-question-cards-bridge.mjs")
        entry_body = re.sub(r"import\s*\{[\s\S]*?\}\s*from\s*\"[^\"]+\";", "", entry_match.group(1))
        bridge_probe = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const body = process.argv[1];
function runBridge({ rejectConnect = false, toolRes = { structuredContent: { ok: true } } } = {}) {
  let resolveConnect, rejectConnectFn, capturedApp;
  const serverCalls = [];
  class FakeApp {
    constructor() { capturedApp = this; }
    connect() {
      if (rejectConnect) return Promise.reject(new Error('boom'));
      return new Promise((r, rej) => { resolveConnect = r; rejectConnectFn = rej; });
    }
    getHostContext() { return null; }
    getHostCapabilities() { return { message: {}, updateModelContext: {} }; }
    callServerTool(arg) { serverCalls.push(arg); return Promise.resolve(toolRes); }
  }
  const win = {};
  vm.runInNewContext(body, {
    App: FakeApp,
    applyDocumentTheme() {},
    applyHostStyleVariables() {},
    window: win,
    console: { error() {} },
  });
  return { win, capturedApp, serverCalls, resolveConnect: () => resolveConnect && resolveConnect(), rejectConnectFn: e => rejectConnectFn && rejectConnectFn(e) };
}
(async () => {
  // Buffered round flushes once connected.
  const b1 = runBridge();
  const delivered = [];
  b1.win.__qcHostBridge.onRound(sc => delivered.push({ sc, canSend: b1.win.__qcHostBridge.canSend() }));
  b1.capturedApp.ontoolresult({ structuredContent: { roundId: 'qc-1', questions: [['T', 'Q?', []]] } });
  assert.equal(delivered.length, 0, 'must not deliver round before connect() finishes');
  b1.resolveConnect();
  for (let i = 0; i < 10; i++) await Promise.resolve();
  assert.equal(delivered.length, 1, 'must flush buffered round once connected');
  assert.equal(delivered[0].canSend, true, 'canSend must be true when buffered round mounts');

  // saveState forwards unlockToken and loadState preserves isError as error:true.
  await b1.win.__qcHostBridge.saveState('qc-1', { privateContent: {} }, { unlockFromRevision: 2, unlockToken: 'tok-9' });
  assert.equal(b1.serverCalls[0].arguments.unlockToken, 'tok-9');
  const bErrLoad = runBridge({ toolRes: { isError: true, content: [{ type: 'text', text: 'disk error' }] } });
  const loadRes = await bErrLoad.win.__qcHostBridge.loadState('qc-1');
  assert.equal(loadRes.error, true, 'loadState must surface isError as error:true');

  // connect() rejection buffered BEFORE onError registers.
  const b2 = runBridge({ rejectConnect: true });
  for (let i = 0; i < 10; i++) await Promise.resolve();
  const errs2 = [];
  b2.win.__qcHostBridge.onError(m => errs2.push(m));
  assert.equal(errs2.length, 1, 'buffered connect failure must deliver to onError');

  // Initial tool isError buffered BEFORE onError registers.
  const b3 = runBridge();
  b3.capturedApp.ontoolresult({ isError: true, content: [{ type: 'text', text: 'Unknown roundId: qc-missing' }] });
  const errs3 = [];
  b3.win.__qcHostBridge.onError(m => errs3.push(m));
  assert.equal(errs3.length, 1);
  assert.match(errs3[0], /Unknown roundId: qc-missing/);
})().catch(err => { console.error(err); process.exit(1); });
"""
        bres = subprocess.run(["node", "-e", bridge_probe, entry_body], text=True, capture_output=True)
        self.assertEqual(bres.returncode, 0, bres.stderr + bres.stdout)

    def test_finish_feature_review_packet_defers_author_material(self):
        # Static package contract. Behavior and missed cases need a separate blind comparison.
        root = PLUGINS / "skill-craft/skills/finish-feature"
        prompt = (root / "references/contrarian-review.md").read_text(encoding="utf-8")
        initial, boundary, deferred = prompt.partition("**Then reconcile.**")
        self.assertTrue(boundary)

        def fields(text):
            return re.findall(r"(?m)^- \*\*(.+?)\*\* — \{\{.+?\}\}", text)

        self.assertEqual(fields(initial), ["Outcome and boundaries", "Candidate", "Sources"])
        self.assertEqual(fields(deferred), ["Decision", "Evidence"])
        self.assertNotIn("diff", initial.lower())
        self.assertIn("candidate diff", deferred)
        alignment = (root.parent / "plan-docs-review/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("defer the entire rendered prompt", alignment)
        self.assertIn("trace backward", deferred.lower())
        self.assertIn("trace forward", deferred.lower())

    def test_finish_feature_ships_one_complete_review_standard(self):
        root = PLUGINS / "skill-craft/skills/finish-feature"
        card = (root / "SKILL.md").read_text(encoding="utf-8")
        prompt = (root / "references/contrarian-review.md").read_text(encoding="utf-8")
        heading = "Let the scenario determine the standard"
        self.assertIn("references/contrarian-review.md#" + heading.lower().replace(" ", "-"), card)
        self.assertIn("## " + heading, prompt)
        areas = re.findall(r"(?m)^\| (\d+)\. [^|]+\|", prompt)
        self.assertEqual(areas, [str(i) for i in range(1, 13)])
        self.assertIn("fresh independent challenge to closure", card)
        for helper in ("scripts/checkpoint.py", "references/recovery.md", "references/iteration.md"):
            self.assertTrue((root / helper).is_file(), helper)

    def test_skill_card_bodies_fit_antigravity_load_limit(self):
        # Antigravity loads only the first 24,000 bytes of each SKILL.md body.
        for card in sorted((ROOT / "skills").glob("*/SKILL.md")):
            text = card.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), f"{card.parent.name}: missing frontmatter")
            _, _, body = text.partition("\n---\n")
            size = len(body.encode("utf-8"))
            self.assertLessEqual(
                size,
                24000,
                f"{card.parent.name}: SKILL.md body is {size} bytes (> 24000 Antigravity load limit)",
            )

    def test_antigravity_manifest_and_root_hooks_validation(self):
        agy_base = {k: v for k, v in self.manifest.items() if k != "license"}
        agy_manifest = dict(agy_base, displayName="Sample")
        self.write_manifest(".antigravity-plugin", dict(agy_manifest, version="9.9.9"))
        self.assert_bad(".antigravity-plugin/plugin.json: manifest version differs")
        self.write_manifest(".antigravity-plugin", agy_base)
        self.assert_bad(".antigravity-plugin/plugin.json: missing displayName")
        self.write_manifest(".antigravity-plugin", dict(agy_manifest, license="MIT"))
        self.assert_bad(".antigravity-plugin/plugin.json: ignored field 'license'")
        self.write_manifest(".antigravity-plugin", agy_manifest)
        self.package.joinpath("hooks.json").write_text("{}")
        self.assert_bad("hooks.json: declares no hook commands")
        self.package.joinpath("hooks.json").write_text(
            json.dumps({"sample": {"Stop": [{"type": "command", "command": "./skills/sample/scripts/missing"}]}})
        )
        self.assert_bad("hooks.json: command must run an executable")
        script = self.skill / "scripts" / "hook-ok"
        script.parent.mkdir(exist_ok=True)
        script.write_text("#!/bin/sh\necho '{}'\n")
        script.chmod(0o755)
        self.package.joinpath("hooks.json").write_text(
            json.dumps({"sample": {"Stop": [{"type": "command", "command": "./skills/sample/scripts/hook-ok"}]}})
        )
        self.assertEqual([], self.check())
        self.package.joinpath("mcp_config.json").write_text("{}")
        self.assert_bad("mcp_config.json: must declare a non-empty mcpServers object")
        self.package.joinpath("mcp_config.json").write_text(
            json.dumps({"mcpServers": {"cards": {"command": "python3", "args": ["${PLUGIN_ROOT}/skills/sample/scripts/missing.py"]}}})
        )
        self.assert_bad("mcp_config.json: server 'cards' must run an executable")
        mcp_script = self.skill / "scripts" / "mcp-ok.py"
        mcp_script.write_text("#!/usr/bin/env python3\n")
        mcp_script.chmod(0o755)
        self.package.joinpath("mcp_config.json").write_text(
            json.dumps({"mcpServers": {"cards": {"hosts": ["antigravity"], "command": "python3", "args": ["${PLUGIN_ROOT}/skills/sample/scripts/mcp-ok.py"]}}})
        )
        self.assert_bad("mcp_config.json: server 'cards' has unexpected keys: hosts")
        self.package.joinpath("mcp_config.json").write_text(
            json.dumps({"mcpServers": {"cards": {"command": "python3", "args": ["${PLUGIN_ROOT}/skills/sample/scripts/mcp-ok.py"]}}})
        )
        self.assertEqual([], self.check())

    def test_validate_antigravity_marketplace_checks_zip_sha(self):
        build_root = Path(self.temp.name) / "build_root"
        pkg = build_root / "plugins" / "skill-craft"
        shutil.copytree(self.package, pkg)
        self.write_manifest_at(pkg / ".claude-plugin" / "plugin.json", dict(self.manifest, name="skill-craft"))
        codex_sc = dict(self.codex, name="skill-craft", interface=dict(self.codex["interface"], defaultPrompt=["Use $skill-craft:sample for this task."]))
        self.write_manifest_at(pkg / ".codex-plugin" / "plugin.json", codex_sc)
        agy_sc = {k: v for k, v in self.manifest.items() if k != "license"} | {"name": "skill-craft", "displayName": "Skill Craft"}
        self.write_manifest_at(pkg / ".antigravity-plugin" / "plugin.json", agy_sc)
        zip_sha = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "antigravity-zip.py"), "--source", str(pkg), "--sha256"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        mp = build_root / ".antigravity-plugin" / "marketplace.json"
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp_data = {
            "name": "whichguy",
            "plugins": [{
                "name": "skill-craft",
                "version": "1.2.3",
                "source": {
                    "type": "archive",
                    "url": "https://github.com/whichguy/skill-craft/releases/download/skill-craft-v1.2.3/skill-craft-1.2.3.zip",
                    "sha256": zip_sha,
                },
            }],
        }
        mp.write_text(json.dumps(mp_data), encoding="utf-8")
        self.assertEqual([], CHECK.validate_antigravity_marketplace(build_root, [pkg]))
        mp_data["plugins"][0]["source"]["sha256"] = "0" * 64
        mp.write_text(json.dumps(mp_data), encoding="utf-8")
        errs = CHECK.validate_antigravity_marketplace(build_root, [pkg])
        self.assertTrue(any("sha256" in e for e in errs), errs)

        catalog_stub = {"geminiExtension": {"name": "skill-craft", "version": "1.2.3", "description": "desc"}}
        self.write_manifest_at(build_root / "gemini-extension.json", catalog_stub["geminiExtension"])
        self.assertEqual([], CHECK.validate_gemini_extension(build_root, catalog_stub))
        self.write_manifest_at(build_root / "gemini-extension.json", {**catalog_stub["geminiExtension"], "version": "9.9.9"})
        gem_errs = CHECK.validate_gemini_extension(build_root, catalog_stub)
        self.assertTrue(any("version" in e for e in gem_errs), gem_errs)

    def test_worktree_inventory_is_fail_closed(self):
        script = ROOT / "skills/finish-feature/scripts/worktree-inventory.mjs"
        self.assertTrue(script.is_file(), script)
        base_dir = Path(self.temp.name) / "wt_inv"
        base_dir.mkdir(parents=True, exist_ok=True)
        non_git = subprocess.run(["node", str(script), "--cwd", str(base_dir)], capture_output=True, text=True)
        self.assertNotEqual(non_git.returncode, 0)

        def g(cwd, *args):
            subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)

        repo = base_dir / "repo"
        repo.mkdir()
        g(repo, "init", "-b", "trunk")
        g(repo, "config", "user.email", "t@t.com")
        g(repo, "config", "user.name", "T")
        (repo / "a.txt").write_text("hi\n", encoding="utf-8")
        g(repo, "add", "a.txt")
        g(repo, "commit", "-m", "init")
        wt_trunk = base_dir / "wt_clean_unknown"
        g(repo, "worktree", "add", str(wt_trunk), "-b", "br/unknown")
        # No origin/main or main -> must fail closed as unknown_base, never landed_droppable.
        res_u = subprocess.run(["node", str(script), "--cwd", str(repo), "--json"], capture_output=True, text=True, check=True)
        data_u = json.loads(res_u.stdout)
        by_br_u = {w["branch"]: w["classification"] for w in data_u["worktrees"]}
        self.assertEqual(by_br_u["br/unknown"], "unknown_base")

        # Now add main + origin/main equivalent and exercise landed/dirty/unmerged/active_cwd.
        g(repo, "branch", "main", "HEAD")
        wt_landed = base_dir / "wt_landed"
        wt_dirty = base_dir / "wt_dirty"
        wt_unmerged = base_dir / "wt_unmerged"
        g(repo, "worktree", "add", str(wt_landed), "-b", "br/landed", "main")
        g(repo, "worktree", "add", str(wt_dirty), "-b", "br/dirty", "main")
        (wt_dirty / "untracked.txt").write_text("x\n", encoding="utf-8")
        g(repo, "worktree", "add", str(wt_unmerged), "-b", "br/unmerged", "main")
        (wt_unmerged / "new.txt").write_text("y\n", encoding="utf-8")
        g(wt_unmerged, "add", "new.txt")
        g(wt_unmerged, "commit", "-m", "wip")

        res = subprocess.run(["node", str(script), "--cwd", str(wt_landed), "--json"], capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        by_br = {w["branch"]: w["classification"] for w in data["worktrees"]}
        self.assertEqual(by_br["br/landed"], "active_cwd")
        self.assertEqual(by_br["br/dirty"], "dirty")
        self.assertEqual(by_br["br/unmerged"], "unmerged_keep")

        res2 = subprocess.run(["node", str(script), "--cwd", str(repo), "--json"], capture_output=True, text=True, check=True)
        by_br2 = {w["branch"]: w["classification"] for w in json.loads(res2.stdout)["worktrees"]}
        self.assertEqual(by_br2["br/landed"], "landed_droppable")

        # Detached-HEAD worktree at base must classify as detached_check (not landed_droppable).
        wt_detached = base_dir / "wt_detached"
        g(repo, "worktree", "add", "--detach", str(wt_detached), "main")
        res_det = subprocess.run(["node", str(script), "--cwd", str(repo), "--json"], capture_output=True, text=True, check=True)
        det_wts = [w for w in json.loads(res_det.stdout)["worktrees"] if w["path"].endswith("wt_detached")]
        self.assertEqual(len(det_wts), 1)
        self.assertIsNone(det_wts[0]["branch"])
        self.assertEqual(det_wts[0]["classification"], "detached_check")

        # Inherited GIT_DIR / GIT_WORK_TREE must NOT trick classification into reporting dirty/unmerged as droppable.
        import os
        poisoned_env = dict(os.environ, GIT_DIR=str(repo / ".git"), GIT_WORK_TREE=str(repo))
        res_env = subprocess.run(["node", str(script), "--cwd", str(repo), "--json"], env=poisoned_env, capture_output=True, text=True, check=True)
        by_br_env = {w["branch"]: w["classification"] for w in json.loads(res_env.stdout)["worktrees"]}
        self.assertEqual(by_br_env["br/dirty"], "dirty")
        self.assertEqual(by_br_env["br/unmerged"], "unmerged_keep")

        # Explicit invalid --base must exit non-zero, and --base HEAD resolves against mainRepo (not per-worktree HEAD).
        bad_base = subprocess.run(["node", str(script), "--cwd", str(repo), "--base", "does-not-exist"], capture_output=True, text=True)
        self.assertNotEqual(bad_base.returncode, 0)
        rel_base = subprocess.run(["node", str(script), "--cwd", str(repo), "--base", "HEAD", "--json"], capture_output=True, text=True, check=True)
        by_br_rel = {w["branch"]: w["classification"] for w in json.loads(rel_base.stdout)["worktrees"]}
        self.assertEqual(by_br_rel["br/unmerged"], "unmerged_keep")

    def test_phase3_neutral_brief_parity_and_json_round_support(self) -> None:
        import shutil
        import tempfile

        node = shutil.which("node")
        self.assertIsNotNone(node, "node is required for cards.html neutral brief parity test")
        skills = ROOT / "skills" / "question-cards"
        render_py = skills / "scripts" / "render.py"
        review_py = skills / "scripts" / "review.py"
        cards_html = (skills / "assets" / "cards.html").read_text(encoding="utf-8")

        payload = {
            "brief": {
                "mode": "grill-with-docs",
                "autoSubmit": False,
                "goal": "Pick storage — safely · v3",
                "plan": "PLAN_LEAK_MARKER",
                "term": "Review lineage",
                "definition": "Tracks originRoundId and originVersion across returns.",
            },
            "questions": [
                [
                    "Store",
                    "Use JSON or SQLite — today?",
                    [
                        ["JSON file", "t1", "p1", "c1", "e1", "i1", "r1"],
                        ["SQLite db", "t2", "p2", "c2", "e2", "i2", "r2"],
                    ],
                    {
                        "handling": "ask",
                        "basis": "BASIS_LEAK_MARKER",
                        "source": "docs/design.md §2 (accepted)",
                        "destination": "DEST_LEAK_MARKER",
                        "weights": [70, 30],
                        "comparison": {
                            "strength": "Clear",
                            "priority": "PRIORITY_LEAK_MARKER",
                            "confidence": "High",
                            "evidence": "EVIDENCE_LEAK_MARKER",
                            "options": [["Strong", "FIT_LEAK_1"], ["Moderate", "FIT_LEAK_2"]],
                        },
                    },
                ],
                [
                    "Default",
                    "Keep atomic write?",
                    [
                        ["Yes", "t1", "p1", "c1", "e1", "i1", "r1"],
                        ["No", "t2", "p2", "c2", "e2", "i2", "r2"],
                    ],
                    {"handling": "decide", "basis": "DECIDE_BASIS_LEAK"},
                ],
            ],
            "comparisons": [[1, "COMP_LEAK_1"], [1, "COMP_LEAK_2"]],
        }
        leaks = [
            "PLAN_LEAK_MARKER", "BASIS_LEAK_MARKER", "DEST_LEAK_MARKER",
            "PRIORITY_LEAK_MARKER", "EVIDENCE_LEAK_MARKER", "FIT_LEAK_1",
            "FIT_LEAK_2", "DECIDE_BASIS_LEAK", "COMP_LEAK_1", "COMP_LEAK_2",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            html_out = tmp_path / "orig.html"
            subprocess.run(
                [sys.executable, "-B", str(render_py), str(html_out)],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                check=True,
            )
            html_text = html_out.read_text(encoding="utf-8")
            rid = re.search(r'<div id="([a-z0-9][a-z0-9_-]{0,63})">', html_text).group(1)
            ver = re.search(r"^const version='([a-f0-9]{64})';$", html_text, re.M).group(1)

            # Build matching Antigravity .json round file (including non-ASCII chars for M1 hash parity).
            import html as html_mod
            import hashlib
            def esc(x):
                if isinstance(x, dict):
                    return {k: esc(v) for k, v in x.items()}
                if isinstance(x, list):
                    return [esc(i) for i in x]
                return html_mod.escape(" ".join(x.split())) if isinstance(x, str) else x
            enc_q = esc(payload["questions"])
            enc_b = esc(payload["brief"])
            json_ver = hashlib.sha256((json.dumps(enc_q) + json.dumps(enc_b)).encode()).hexdigest()
            json_out = tmp_path / "orig.json"
            json_out.write_text(json.dumps({
                "roundId": "qc-json-parity-1",
                "version": json_ver,
                "brief": enc_b,
                "questions": enc_q,
                "comparisons": [],
                "showComparison": False,
                "review": None,
                "binding": "",
            }), encoding="utf-8")

            # Scope=round WITHOUT "view" must match cards.html (ask -> unanswered, no preview leak).
            req_html = {"round": rid, "version": ver, "index": 0, "answers": [0, 0], "picked": [False, False], "custom": ["   ", ""], "scope": "round", "mode": "independent"}
            req_json = {**req_html, "round": "qc-json-parity-1", "version": json_ver}
            r_html = subprocess.run([sys.executable, "-B", str(review_py), str(html_out)], input=json.dumps(req_html), text=True, capture_output=True, check=True)
            r_json = subprocess.run([sys.executable, "-B", str(review_py), str(json_out)], input=json.dumps(req_json), text=True, capture_output=True, check=True)
            brief_html = json.loads(r_html.stdout)
            brief_json = json.loads(r_json.stdout)
            self.assertEqual(brief_html, brief_json)
            self.assertEqual(brief_html[0]["status"], "unanswered")
            self.assertNotIn("preview", brief_html[0])
            self.assertEqual(brief_html[0]["goal"], "Pick storage — safely · v3")
            self.assertEqual(brief_html[0]["term"], "Review lineage")
            self.assertEqual(brief_html[0]["source"], "docs/design.md §2 (accepted)")
            self.assertEqual(brief_html[1]["status"], "decide")
            self.assertEqual(brief_html[1]["preview"], "Yes")
            for leak in leaks:
                self.assertNotIn(leak, r_html.stdout)
                self.assertNotIn(leak, r_json.stdout)

            # Verify render.py review return records originRoundId, originVersion, actualRoute, reviewerRef.
            rev_out = tmp_path / "rev.html"
            rev_payload = {
                "request": {**req_html, "scope": "answer"},
                "actualRoute": "independent",
                "reviewerRef": "agent:rev_1",
                "findings": ["Obj", "Alt", "Assess"],
            }
            subprocess.run(
                [sys.executable, "-B", str(render_py), str(rev_out), str(html_out)],
                input=json.dumps(rev_payload),
                text=True,
                capture_output=True,
                check=True,
            )
            rev_text = rev_out.read_text(encoding="utf-8")
            rev_obj = json.loads(re.search(r"^const review=(.*);$", rev_text, re.M).group(1))
            self.assertEqual(rev_obj["originRoundId"], rid)
            self.assertEqual(rev_obj["originVersion"], ver)
            self.assertEqual(rev_obj["actualRoute"], "independent")
            self.assertEqual(rev_obj["reviewerRef"], "agent:rev_1")
            self.assertNotIn("docs", rev_obj)

            # F2: render.py with resume + caller comparisons preserves override instead of overwriting with original.
            rev_cmp_out = tmp_path / "rev-cmp.html"
            rev_cmp_payload = {
                "request": {
                    **req_html,
                    "scope": "answer",
                    "resume": {
                        "revision": 1, "editing": False, "returnTo": 0, "returnDone": False,
                        "returnDeep": False, "expanded": False, "separate": False, "compare": False, "done": False,
                    },
                },
                "comparisons": [[1, "NEW_COMP_OVERRIDE"], [1, "NEW_COMP_2"]],
                "findings": ["Obj", "Alt", "Assess"],
            }
            subprocess.run(
                [sys.executable, "-B", str(render_py), str(rev_cmp_out), str(html_out)],
                input=json.dumps(rev_cmp_payload),
                text=True,
                capture_output=True,
                check=True,
            )
            rev_cmp_text = rev_cmp_out.read_text(encoding="utf-8")
            self.assertIn("NEW_COMP_OVERRIDE", rev_cmp_text)
            self.assertNotIn("COMP_LEAK_1", rev_cmp_text)

            # F6: render.py rejects .json original (prevents silent brief=null), and review.py rejects invalid JSON roundId.
            bad_render_json = subprocess.run(
                [sys.executable, "-B", str(render_py), str(tmp_path / "rev-json.html"), str(json_out)],
                input=json.dumps({"request": {**req_json, "scope": "answer"}, "findings": ["O", "A", "S"]}),
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(bad_render_json.returncode, 0)
            bad_json_rid = tmp_path / "bad-rid.json"
            bad_json_ver = hashlib.sha256((json.dumps(enc_q) + json.dumps(enc_b)).encode()).hexdigest()
            bad_json_rid.write_text(json.dumps({
                "roundId": "../evil", "version": bad_json_ver, "brief": enc_b, "questions": enc_q,
            }), encoding="utf-8")
            bad_rev_rid = subprocess.run(
                [sys.executable, "-B", str(review_py), str(bad_json_rid)],
                input=json.dumps({**req_json, "round": "../evil", "version": bad_json_ver}),
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(bad_rev_rid.returncode, 0)

            # Verify cards.html buildNeutralReviewBrief matches review.py identically.
            js_script = tmp_path / "parity.mjs"
            js_script.write_text(f"""
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const html = fs.readFileSync({json.dumps(str(skills / 'assets' / 'cards.html'))}, 'utf8');
const start = html.indexOf('<script>') + 8;
const end = html.lastIndexOf('</script>');
let src = html.slice(start, end);
const payload = {json.dumps(json.loads(json_out.read_text(encoding='utf-8')))};
src = src
  .replace('__QUESTIONS__', JSON.stringify(payload.questions))
  .replace('__BRIEF__', JSON.stringify(payload.brief))
  .replace('__VERSION__', payload.version)
  .replace('__REVIEW__', 'null')
  .replace('__BINDING__', '""')
  .replace('__COMPARISONS__', '[]')
  .replace('__SHOW_COMPARISON__', 'false');
const sent = [];
const mkEl = () => ({{
  innerHTML: '', textContent: '', value: '', checked: false, style: {{ setProperty(){{}} }},
  classList: {{ remove(){{}}, add(){{}}, contains(){{ return false; }} }},
  querySelector(){{ return mkEl(); }}, querySelectorAll(){{ return []; }},
  addEventListener(){{}}, append(){{}}, insertAdjacentHTML(){{}}, setAttribute(){{}}, remove(){{}},
  scrollIntoView(){{}}, getBoundingClientRect(){{ return {{ top: 0 }}; }}, contains(){{ return false; }},
}});
const app = mkEl();
const root = Object.assign(mkEl(), {{ id: payload.roundId, querySelector: sel => sel === '#app' ? app : mkEl() }});
const ctx = vm.createContext({{
  console, setTimeout, clearTimeout, TextEncoder, JSON, Object, Array, Number, String, Boolean, Math, Date, RegExp, Promise, Error,
  performance: {{ now: () => 0 }},
  navigator: {{ userActivation: {{ isActive: true }} }},
  window: {{
    addEventListener(){{}},
    __qcHostBridge: {{
      onRound(fn){{ fn(payload); }},
      onError(){{}},
      canSend: () => true,
      canContext: () => false,
      loadState: async () => ({{ found: false, state: null }}),
      saveState: async () => ({{ ok: true }}),
      sendMessage: async (m) => {{ sent.push(m); return {{}}; }},
    }},
  }},
  document: {{
    hidden: false, hasFocus: () => true, activeElement: null,
    getElementById: () => root,
    addEventListener(){{}},
    createElement: () => ({{ set innerHTML(v){{ this.value = v.replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&#x27;/g,"'").replace(/&amp;/g,'&'); }}, value: '' }}),
  }},
}});
vm.runInContext(src, ctx);
await new Promise(r => setImmediate(r));
app.onchange({{ target: {{ matches: s => s === '.fresh', checked: true }} }});
app.onclick({{ target: {{ closest: s => s === 'button' ? {{ dataset: {{ act: 'round' }}, disabled: false }} : null }} }});
await new Promise(r => setImmediate(r));
assert.equal(sent.length, 1);
const text = sent[0].text;
assert.match(text, /no writes, no implementation, no messaging/);
const jsBrief = JSON.parse(text.slice(text.indexOf('[')));
console.log(JSON.stringify(jsBrief));
""", encoding="utf-8")
            js_res = subprocess.run([node, str(js_script)], text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(js_res.stdout), brief_json)

    def write_manifest_at(self, target: Path, value: dict):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value), encoding="utf-8")

    # A second top-level skills/<x>/SKILL.md is no longer a failure: bundling
    # more than one skill in the package is exactly the current design (see
    # test_nested_public_skill for the guard that does still apply — a
    # SKILL.md nested *inside* a skill's own tree rather than at its root).


if __name__ == "__main__":
    unittest.main()
