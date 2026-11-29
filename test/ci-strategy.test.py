#!/usr/bin/env python3
"""Contract tests for the portable skills/ci-strategy package."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "ci-strategy"
CARD = SKILL_DIR / "SKILL.md"
EXPECTED_REFS = (
    "references/tier-model.md",
    "references/audit-playbook.md",
    "references/anti-patterns.md",
)


def _split_frontmatter(text: str) -> tuple[str, str]:
    if not text.startswith("---\n"):
        raise AssertionError("SKILL.md must start with YAML frontmatter")
    close = text.find("\n---\n", 3)
    if close < 0:
        raise AssertionError("SKILL.md frontmatter closing --- not found")
    return text[4:close], text[close + 5 :]


class CIStrategySkillTests(unittest.TestCase):
    def test_frontmatter_and_portability_contract(self) -> None:
        text = CARD.read_text(encoding="utf-8")
        fm, body = _split_frontmatter(text)
        self.assertRegex(fm, r"(?m)^name:\s*ci-strategy\s*$")
        self.assertRegex(fm, r"(?m)^version:\s*\d+\.\d+\.\d+\s*$")
        self.assertRegex(fm, r"(?m)^license:\s*MIT\s*$")
        self.assertRegex(fm, r"(?m)^\s+kind:\s*prompt-only\s*$")
        desc_match = re.search(r"(?m)^description:\s*>-?\s*\n((?:[ \t]+.*\n)*)", fm)
        self.assertIsNotNone(desc_match, "folded description block expected")
        desc = " ".join(line.strip() for line in desc_match.group(1).splitlines() if line.strip())
        self.assertTrue(desc.startswith("Use when"), f"description must start with 'Use when': {desc!r}")
        self.assertLessEqual(len(desc), 1024)
        self.assertTrue(body.strip())

        for forbidden in (
            "allowed-tools:",
            "`skills/",
            "AskUserQuestion",
            "superpowers:",
            "npm test",
            "git -C",
            "plan-test",
            "closed-loop",
        ):
            self.assertNotIn(forbidden, text)
        self.assertNotRegex(text, re.compile(r"\b(?:sonnet|opus|gpt-|claude-)\b", re.I))

    def test_references_resolve_with_zero_orphans(self) -> None:
        text = CARD.read_text(encoding="utf-8")
        actual_refs = sorted(p.relative_to(SKILL_DIR).as_posix() for p in (SKILL_DIR / "references").rglob("*.md"))
        self.assertEqual(actual_refs, sorted(EXPECTED_REFS))
        for rel in EXPECTED_REFS:
            with self.subTest(reference=rel):
                self.assertIn(rel, text)
                ref_text = (SKILL_DIR / rel).read_text(encoding="utf-8")
                self.assertTrue(ref_text.strip())
                self.assertNotIn("`skills/", ref_text)
                self.assertNotRegex(ref_text, re.compile(r"\b(?:sonnet|opus|gpt-|claude-)\b", re.I))

    def test_methodology_covers_four_tiers_hub_escalation_smoke_cap_contention_and_release_gate(self) -> None:
        combined = "\n".join(
            p.read_text(encoding="utf-8") for p in [CARD, *(SKILL_DIR / r for r in EXPECTED_REFS)]
        ).lower()
        for phrase in (
            "tier 0",
            "tier 1",
            "tier 2",
            "tier 3",
            "<= 30s",
            "never substitute a partial subset for a hub",
            "publish/tag releases only after tier 3 passes",
            "total suite cpu-seconds",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, combined)


if __name__ == "__main__":
    unittest.main()
