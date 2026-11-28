#!/usr/bin/env python3
"""Static marketplace-portability contracts for prompt-only skills.

These checks deliberately inspect skill cards only.  They prove that packaged
instructions do not require this author's named agents, home directories, or
model catalog; they do not claim that a host completed a model evaluation.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
PROMPT_LEAVES = (
    "ci-strategy",
    "compare-prompts",
    "c-plan",
)


def card(leaf: str) -> str:
    return (SKILLS / leaf / "SKILL.md").read_text(encoding="utf-8")


class PromptMarketplaceContractTests(unittest.TestCase):
    def test_owned_prompt_leaves_have_canonical_cards(self) -> None:
        for leaf in PROMPT_LEAVES:
            with self.subTest(leaf=leaf):
                body = card(leaf)
                self.assertIn(f"name: {leaf}", body)
                self.assertIn("kind: prompt-only", body)
                self.assertNotIn("allowed-tools:", body)

    def test_benchmark_models_are_host_valid_and_trials_remain_independent(self) -> None:
        body = card("compare-prompts")
        self.assertNotRegex(body, re.compile(r"claude-[A-Za-z0-9_.-]+", re.I))
        self.assertIn("host-default model", body)
        self.assertIn("fresh independent session", body)

    def test_prompt_suite_resolves_siblings_and_detects_target_tests(self) -> None:
        body = card("c-plan")
        self.assertRegex(
            body,
            re.compile(r"target\s+repository's\s+actual\s+test\s+command"),
        )
        self.assertNotIn("<repo-root>/..", body)
        self.assertNotIn("In this repo:", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
