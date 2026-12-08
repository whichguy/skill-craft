#!/usr/bin/env python3
"""The scoring rule's id is kept beside every stored mutation ratio (SPEC, Comparability).

A mutation ratio belongs to one scoring rule (``operator_id``); two ratios of different rules cannot be told apart
unless the id is kept with each. These checks cover the two places outside ``result.json`` that store a ratio: the
voyage's closing audit (``sail_lib/holistic.py``) and the ladder's rung row (``ladder.py``). No host, model or network.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "test" / "shiploop_e2e"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import ladder  # noqa: E402
from sail_lib import holistic  # noqa: E402


def _result(mutation: dict) -> dict:
    return {"case": "battleship", "host": "antigravity", "model": "m1", "pass": True, "outcome_class": "passed",
            "process": {"elapsed_seconds": 10.0, "resumes": 0, "sessions": [{}]},
            "left_behind": {"reaped": [], "survived": []}, "checks": [{"pass": True}],
            "quality": {"mutation": mutation}}


# The shape of a saved delivery scored under js-2 (its two check scripts still counted as product).
OLD_RULE = {"observed": True, "operator_id": "js-2", "sites": 137, "killed": 69, "survived": 68, "ratio": 0.5036,
            "loaded_ratio": 0.8313,
            "per_file": {"lib/game.js": {"sites": 53, "killed": 45, "survived": 8, "loaded_by_tests": True},
                         "scripts/browser-check.js": {"sites": 36, "killed": 0, "survived": 36, "loaded_by_tests": False},
                         "scripts/live-http-check.js": {"sites": 18, "killed": 0, "survived": 18, "loaded_by_tests": False},
                         "server.js": {"sites": 30, "killed": 24, "survived": 6, "loaded_by_tests": True}}}
NOT_OBSERVED = {"observed": False, "reason": "its tests bind a fixed port; not run"}


class HolisticAuditKeepsTheRuleTest(unittest.TestCase):
    def audit(self, mutations: dict[str, dict]) -> tuple[dict, str]:
        with tempfile.TemporaryDirectory() as folder:
            campaign = Path(folder)
            rungs = []
            for case, mutation in mutations.items():
                run_dir = campaign / "live" / f"{case}-c1"
                run_dir.mkdir(parents=True)
                (run_dir / "result.json").write_text(json.dumps(_result(mutation)), encoding="utf-8")
                rungs.append({"case": case, "status": "PASS", "attempts": [{"cycle": 1, "run_dir": str(run_dir)}]})
            audit = holistic.build_holistic_audit(campaign, {"campaign_id": "c", "rungs": rungs})
            stored = json.loads((campaign / "voyage-holistic-audit.json").read_text(encoding="utf-8"))
            self.assertEqual(stored, audit)
            return audit, (campaign / "voyage-holistic-audit.md").read_text(encoding="utf-8")

    def test_each_rung_keeps_the_rule_of_its_ratio(self):
        current = {**OLD_RULE, "operator_id": "js-3", "ratio": 0.8313}
        audit, markdown = self.audit({"battleship": OLD_RULE, "checkers": current, "hello": NOT_OBSERVED})
        rows = {row["case"]: row for row in audit["rung_health"]}
        self.assertEqual((rows["battleship"]["mutation_ratio"], rows["battleship"]["loaded_mutation_ratio"],
                          rows["battleship"]["mutation_operator_id"]), (0.5036, 0.8313, "js-2"))
        self.assertEqual((rows["checkers"]["mutation_ratio"], rows["checkers"]["mutation_operator_id"]), (0.8313, "js-3"))
        self.assertEqual((rows["hello"]["mutation_ratio"], rows["hello"]["mutation_operator_id"]), (None, None))
        table = {line.split("|")[1].strip(): line for line in markdown.splitlines() if line.startswith("| `")}
        self.assertIn("| 0.5036 | 0.8313 | js-2 |", table["`battleship`"])
        self.assertIn("| 0.8313 | 0.8313 | js-3 |", table["`checkers`"])
        self.assertIn("| - | - | - |", table["`hello`"])
        self.assertIn("| Mut Ratio | Loaded Ratio | Mut Rule |", markdown)


class LadderRowKeepsTheRuleTest(unittest.TestCase):
    def collect(self, mutation: dict) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            rung_dir = Path(folder) / "battleship"
            rung_dir.mkdir()
            (rung_dir / "result.json").write_text(json.dumps(_result(mutation)), encoding="utf-8")
            return ladder._collect_rung_artifacts(rung_dir, case_name="battleship")

    def test_the_row_keeps_the_rule_beside_the_ratio_and_the_page_shows_it(self):
        art = self.collect(OLD_RULE)
        summary = art["summary"]
        self.assertEqual((summary["mutation_ratio"], summary["mutation_operator_id"]), (0.5036, "js-2"))
        page = ladder.render_summary_html({"rungs": [{"case": "battleship", "pass": True, "artifacts": art}]})
        cells = page.split("<tbody>", 1)[1].split("<td>")  # case, elapsed, checks, held-out, mutation, health, links
        self.assertIn("rule js-2", cells[5].split("</td>", 1)[0])

    def test_a_row_without_a_measured_ratio_names_no_rule(self):
        summary = self.collect(NOT_OBSERVED)["summary"]
        self.assertEqual((summary["mutation_ratio"], summary["mutation_operator_id"]), (None, None))


if __name__ == "__main__":
    unittest.main()
