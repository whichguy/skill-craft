"""Deterministic reproduction of the StoryRenderTests digest flake.

Usage: python3 repro.py <worktree> <test-file>

The renderer stamps ``datetime.now(timezone.utc)`` into the observer block when a snapshot carries no
``generated_at``. This script swaps the renderer module's ``datetime`` for a clock that moves one second on every
read, so every render lands in a different wall-clock second (what a heavily loaded run does by chance when a
second boundary falls between two renders). It then (1) shows the observer block's text from two renders of the
same snapshot and the lines that differ, and (2) runs the one test method from <test-file> under that clock.
Exit status: 0 when the test passes under the ticking clock, 1 when it fails.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import difflib
import importlib.util
from pathlib import Path
import re
import sys
import unittest

worktree, test_file = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(worktree / "skills" / "shiploop" / "scripts"))
spec = importlib.util.spec_from_file_location("render_test_under_repro", test_file)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
renderer = module.progress_render
print("renderer:", renderer.__file__)
print("test file:", test_file)


class TickingClock(datetime):
    """``datetime`` whose ``now`` advances one second per call, from a fixed origin."""

    reads = 0

    @classmethod
    def now(cls, tz=None):
        cls.reads += 1
        return datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc) + timedelta(seconds=cls.reads)


renderer.datetime = TickingClock

# 1. Which text inside the observer block differs between two renders of the same snapshot.
observer = re.compile(r'<section data-key="observer" data-rev="([0-9a-f]{16})"(.*?)</section>', re.S)
first, second = (observer.search(renderer.render(module.story_snapshot())) for _ in range(2))
print("\n[1] two renders of the same story_snapshot()")
print("observer data-rev:", first.group(1), "then", second.group(1),
      "(moved)" if first.group(1) != second.group(1) else "(same)")
split = lambda match: re.sub(r"(<(?:span|strong|div|button))", r"\n\1", match.group(2)).splitlines()
for line in difflib.unified_diff(split(first), split(second), "render 1", "render 2", lineterm="", n=0):
    print("   ", line)
print("clock reads so far:", TickingClock.reads)

# 2. The test itself under the ticking clock.
print("\n[2] StoryRenderTests.test_a_block_digest_follows_its_html_and_nothing_else under the ticking clock")
TickingClock.reads = 0
suite = unittest.TestSuite([module.StoryRenderTests("test_a_block_digest_follows_its_html_and_nothing_else")])
result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
print("clock reads during the test:", TickingClock.reads)
print("RESULT:", "PASS" if result.wasSuccessful() else "FAIL")
sys.exit(0 if result.wasSuccessful() else 1)
