#!/usr/bin/env python3
"""Hermetic tests for the consumer contract's engine data (slice 4a, docs/shiploop-consumer-contract-2026-10-11.md 0A).

Owner directive: every output ShipLoop produces is made for a named consumer, in the form and at the moment it reads it,
and a stage works from its packet alone (context is cleared between stages).  These tests pin the data the packets quote:
the whole-file READS table, the run baseline and its spec diff, the lessons commit and its quote at the next intake, the
hand-off result fields with their shapes and gates, the open items, and the CONSUMES table with its resolver.

Expected tables are written out by hand here, never read back from READS or CONSUMES (no circular test).
"""
from __future__ import annotations

import contextlib
import base64
import hashlib
import html
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import state_home

state_home.isolate()

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/shiploop/scripts"))
sys.path.insert(0, str(ROOT / "test"))
import shiploop_expectations as expectations  # noqa: E402
import shiploop_follow_on as follow_on  # noqa: E402
import shiploop_head_plans as plans  # noqa: E402
import shiploop_knowledge_home as knowledge  # noqa: E402
import shiploop_navigator as navigator  # noqa: E402
import shiploop_primary as primary  # noqa: E402
import shiploop_test_layers as layers  # noqa: E402
import shiploop_stage_spec as stage_spec  # noqa: E402
from shiploop_improve_route import with_route  # noqa: E402


CLI = ROOT / "skills/shiploop/scripts/shiploop"
CARD = ROOT / "skills/improve/SKILL.md"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


LESSONS = {"learned": "lightning__Tab creates no tab.\nA second line stays.",
           "considerations": "Confirm tabs with sf org list metadata.",
           "open_next": "TC-13 and TC-14 need a person in a browser."}


class RepoCase(unittest.TestCase):
    """A real Git repository with one commit and a run state in it; a run folder beside it."""

    def setUp(self) -> None:
        isolated = mock.patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
        isolated.start()
        self.addCleanup(isolated.stop)
        temp = tempfile.TemporaryDirectory(prefix="shiploop-handoff-")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "repo"
        self.root = self.base / "run"
        self.repo.mkdir()
        self.root.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "h@example.invalid")
        git(self.repo, "config", "user.name", "H")
        git(self.repo, "config", "commit.gpgsign", "false")
        git(self.repo, "config", "core.hooksPath", os.devnull)
        (self.repo / "app.py").write_text("x = 1\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        self.state = {"repo": str(self.repo), "prompt": "Add a Fleet command tab to the Battleship game.",
                      "run_id": "nav-0123456789abcdef", "execution_mode": "navigator", "history": [],
                      "accepted": {}}

    def home(self, name: str, text: str) -> Path:
        path = self.repo / knowledge.HOME / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def head(self) -> str:
        return git(self.repo, "rev-parse", "HEAD").strip()

    def write_baseline(self, rev: str = "HEAD") -> None:
        """The run baseline (starting-bytes snapshot, then HEAD pointer) as ``init`` would have recorded it at ``rev``."""
        head = git(self.repo, "rev-parse", rev).strip()
        files = {}
        for name in knowledge._SPEC_DIFF_FILES:
            shown = subprocess.run(["git", "-C", str(self.repo), "show", rev + ":" + name], capture_output=True)
            files[name] = None if shown.returncode else base64.b64encode(shown.stdout).decode("ascii")
        (self.root / knowledge.RUN_STARTING_KNOWLEDGE).write_text(
            json.dumps({"version": 1, "head": head, "files": files}, sort_keys=True) + "\n")
        (self.root / knowledge.RUN_BASELINE).write_text(head + "\n")


# ---------------------------------------------------------------------------------------------------------- READS (D1)

_S, _E, _A = "spec.md", "environment.md", "architecture.md"
EXPECTED_READS = {
    "intake": (_S, _E, _A), "discovery": (), "research": (), "spec": (), "test-strategy": (_S,),
    "plan": (_S, _E, _A), "prepare": (_E,), "step-plan": (_S, _E, _A), "test-spec": (_S, _E, _A),
    "validate-existing": (_E, _A), "implement": (_E, _A), "test": (_E, _A), "document": (_S, _E, _A),
    "reflect-and-revise": (_S, _E, _A), "system-test-author": (_S, _E, _A), "system-test": (_E, _A), "product-acceptance": (_S, _E),
    "release-plan": (_E,), "release-check": (_E,), "release": (_E,), "release-verify": (), "operations": (_E,),
    "handoff": (),
}


class ReadsTests(RepoCase):
    def test_every_stage_has_the_row_the_contract_names(self) -> None:
        self.assertEqual(set(EXPECTED_READS), set(stage_spec.STAGES))
        self.assertEqual(dict(knowledge.READS), EXPECTED_READS)

    def test_each_file_is_quoted_whole_and_uncut_by_absolute_path(self) -> None:
        long = "## Requirements\n\n" + "".join("- R-%d: requirement %d %s\n" % (n, n, "x" * 80) for n in range(1, 400))
        self.assertGreater(len(long), 30000)
        self.home("spec.md", "﻿" + long)                    # a byte-order mark is no part of the text
        self.home("architecture.md", "## Stack\n\nPython.\n")
        quotes = knowledge.reads_quotes(self.state, "intake")
        self.assertEqual([quote.file for quote in quotes], [_S, _E, _A])
        self.assertEqual([quote.path for quote in quotes],
                         [self.repo / knowledge.HOME / name for name in (_S, _E, _A)])
        self.assertEqual(quotes[0].text, long)
        self.assertIsNone(quotes[1].text)                            # absent
        self.assertEqual(quotes[2].text, "## Stack\n\nPython.\n")

    def test_a_blank_or_unreadable_file_is_none_and_a_stage_with_no_row_quotes_nothing(self) -> None:
        self.home("environment.md", "  \n\n")
        (self.repo / knowledge.HOME / "architecture.md").mkdir()      # not a regular file
        quotes = knowledge.reads_quotes(self.state, "test")
        self.assertEqual([(quote.file, quote.text) for quote in quotes], [(_E, None), (_A, None)])
        self.assertEqual(knowledge.reads_quotes(self.state, "handoff"), [])

    def test_an_unknown_stage_raises(self) -> None:
        with self.assertRaises(ValueError):
            knowledge.reads_quotes(self.state, "select-work")

class QuotedBelowTests(RepoCase):
    """A duty says a file is "quoted below" only for a stage whose packet quotes it (U11, rev 4 Step 8.1): the spec duty
    said so of KNOWLEDGE/spec.md while the spec stage reads nothing whole, so a cleared model looked for a quote that is not
    in its packet."""

    def duties(self):
        import shiploop_prompts as prompts
        for stage in prompts.STAGES:
            for route in prompts.DELEGATIONS:
                yield stage, prompts.duty(stage, delegation=route)

    def test_a_duty_names_a_file_as_quoted_below_only_when_its_stage_reads_that_file_whole(self) -> None:
        said = set()
        for stage, text in self.duties():
            for found in re.finditer(r"KNOWLEDGE/([\w.]+)[^\n]{0,80}\(quoted below\)", text):
                said.add(stage)
                self.assertIn(found.group(1), EXPECTED_READS[stage], stage + " says " + found.group(0))
        # A duty may instead tell the reader to reopen the file. No duty must claim a quote exists.
        self.assertNotIn("spec", said)

    def test_the_spec_stage_quotes_nothing_so_its_duty_tells_it_to_read_the_file(self) -> None:
        import shiploop_prompts as prompts
        self.home("spec.md", "## Requirements\n\n- R-1: Place a fleet.\n")
        self.assertEqual(navigator.reads_lines(self.state, "spec"), [])
        duty = " ".join(prompts.duty("spec", delegation="inline").split())
        self.assertRegex(duty, r"(?:Start from KNOWLEDGE/spec\.md \(read it whole\)|Read KNOWLEDGE/spec\.md whole)")
        self.assertNotIn("quoted below", duty)

    def test_test_strategy_lists_the_spec_by_contents_and_is_handed_the_spec_diff(self) -> None:
        self.home("spec.md", "## Requirements\n\n- R-1: Place a fleet.\n")
        lines = navigator.reads_lines(self.state, "test-strategy")
        self.assertEqual(lines, [navigator.READS_HEAD, "KNOWLEDGE/spec.md (39 bytes, 3 lines), contents:", "  ## Requirements: R-1"])
        self.assertEqual(navigator.CONSUMES["test-strategy"], ("spec_diff",))



# ------------------------------------------------------------------------------------------------ entries (2.3)

SPEC = """# Spec

## Requirements

- R-1: Place a fleet.
  Ships may not overlap,
  and they stay on the board.
- **R-2** Reload keeps the fleet; this differs from R-1 and from R-10.
lazy continuation of R-2

    indented after a blank line still belongs to R-2
- R-10: Ten.

| ID | Text |
|---|---|
| R-3 | A table row. |
| R-4 | Another row. |

### R-5 A heading requirement

Its body, with a mention of R-9 inside.

```text
R-6: inside a fence, not an entry
```

#### R-7 A deeper heading inside R-5

## Retired

1. R-8: Dropped because R-1 covers it.
R-11: a paragraph entry.
R-1: a later start for R-1 is ignored.
"""


class EntryTests(RepoCase):
    def test_entry_starts_in_list_bold_table_heading_ordered_and_paragraph_form(self) -> None:
        self.home("spec.md", SPEC)
        self.assertEqual(knowledge.entry_text(self.repo, "R-1"),
                         "- R-1: Place a fleet.\n  Ships may not overlap,\n  and they stay on the board.")
        self.assertEqual(knowledge.entry_text(self.repo, "R-2"),
                         "- **R-2** Reload keeps the fleet; this differs from R-1 and from R-10.\n"
                         "lazy continuation of R-2\n\n    indented after a blank line still belongs to R-2")
        self.assertEqual(knowledge.entry_text(self.repo, "R-10"), "- R-10: Ten.")
        self.assertEqual(knowledge.entry_text(self.repo, "R-3"), "| R-3 | A table row. |")
        self.assertEqual(knowledge.entry_text(self.repo, "R-5"),
                         "### R-5 A heading requirement\n\nIts body, with a mention of R-9 inside.\n\n```text\n"
                         "R-6: inside a fence, not an entry\n```\n\n#### R-7 A deeper heading inside R-5")
        # another entry start of the same prefix ends a span, and only the first start of an ID counts
        self.assertEqual(knowledge.entry_text(self.repo, "R-8"), "1. R-8: Dropped because R-1 covers it.")
        self.assertEqual(knowledge.entry_text(self.repo, "R-11"), "R-11: a paragraph entry.")

    def test_a_mention_a_fence_or_another_number_is_no_entry_and_retired_is_flagged(self) -> None:
        self.home("spec.md", SPEC)
        self.assertIsNone(knowledge.entry_text(self.repo, "R-9"))     # only mentioned
        self.assertIsNone(knowledge.entry_text(self.repo, "R-6"))     # inside a fence
        self.assertIsNotNone(knowledge.entry_text(self.repo, "R-7"))  # a heading of its own
        found = knowledge.entries(self.repo, "spec.md")
        self.assertFalse(found["R-1"].retired)
        self.assertTrue(found["R-8"].retired)
        self.assertEqual(sorted(found, key=lambda ident: int(ident[2:])),
                         ["R-1", "R-2", "R-3", "R-4", "R-5", "R-7", "R-8", "R-10", "R-11"])
        self.assertTrue(found["R-11"].retired)

    def test_decisions_come_from_the_architecture_and_a_malformed_id_raises(self) -> None:
        self.home("architecture.md", "## Decisions\n\n- AD-1: Plain modules.\n\n## Superseded\n\n- AD-2: Classes.\n")
        self.assertEqual(knowledge.entry_text(self.repo, "AD-1"), "- AD-1: Plain modules.")
        self.assertTrue(knowledge.entries(self.repo, "architecture.md")["AD-2"].retired)
        self.home("architecture.md", "## Decisions\n\n- AD-1: Plain modules.\n\n## Superseded decisions\n\n- AD-2: Classes.\n")
        self.assertTrue(knowledge.entries(self.repo, "architecture.md")["AD-2"].retired)   # the title starts with it
        self.assertIsNone(knowledge.entry_text(self.repo, "R-1"))      # spec.md absent
        for bad in ("R1", "D-1", "R-1a", " R-1"):
            with self.assertRaises(ValueError):
                knowledge.entry_text(self.repo, bad)

    def test_a_heading_or_list_start_outranks_an_earlier_table_row_or_plain_line_of_the_id(self) -> None:
        # Owner decision D8, 2026-10-28: the first start counted, so an overview sentence or a summary row stood for the
        # entry below it, and the superseded AD-4 read as current.  Over past E2E runs' knowledge files this rule moved 27
        # entries, every one from such a line to its heading (docs/experiments/brownfield-baseline-20261028/entry_starts.py).
        self.home("architecture.md", "# Architecture\n\n## Overview\n\nAD-4 and AD-10 appear under Superseded.\n\n"
                  "| ID | Decision |\n|---|---|\n| AD-1 | Plain modules |\n\n## Decisions\n\n### AD-1 Plain modules\n\n"
                  "Why: no build step.\n\n## Superseded\n\n### AD-4 The number is the ID\n\nSuperseded by AD-1.\n")
        found = knowledge.entries(self.repo, "architecture.md")
        self.assertEqual(found["AD-1"], knowledge.Entry("### AD-1 Plain modules\n\nWhy: no build step.", False))
        self.assertEqual(found["AD-4"], knowledge.Entry("### AD-4 The number is the ID\n\nSuperseded by AD-1.", True))
        self.assertNotIn("AD-10", found)                                  # a mention inside a line
        self.assertEqual(knowledge.outline((self.repo / knowledge.HOME / "architecture.md").read_text(), "architecture.md"), [
            knowledge.Section(1, "Architecture", ()), knowledge.Section(2, "Overview", ()),
            knowledge.Section(2, "Decisions", (("AD-1", "AD-1 Plain modules"),)),
            knowledge.Section(2, "Superseded", (("AD-4", "AD-4 The number is the ID"),))])

    def test_stacked_markdown_openers_match_entries_outline_and_prefixed_patterns(self) -> None:
        spec_text = (
            "# Spec\n\n## Requirements\n\n"
            "- **`R-1`**: Keep stacked code and bold openers.\n"
            "  Inline mention **`R-9`** mid-line must not start an entry.\n"
            "### *`NFR-1`* Light theme default.\n"
            "  Body for NFR-1.\n"
        )
        arch_text = (
            "# Architecture\n\n## Decisions\n\n"
            "- [**AD-2**] Linked bold bracket opener.\n"
        )
        self.home("spec.md", spec_text)
        self.home("architecture.md", arch_text)
        self.assertEqual(
            knowledge.entry_text(self.repo, "R-1"),
            "- **`R-1`**: Keep stacked code and bold openers.\n  Inline mention **`R-9`** mid-line must not start an entry.",
        )
        self.assertIsNone(knowledge.entry_text(self.repo, "R-9"))
        self.assertEqual(knowledge.entry_text(self.repo, "AD-2"), "- [**AD-2**] Linked bold bracket opener.")
        spec_entries = knowledge.entries(self.repo, "spec.md")
        self.assertEqual(sorted(spec_entries), ["R-1"])
        nfr_entries = knowledge._entries(spec_text, prefix="NFR", moved="Retired")
        self.assertIn("NFR-1", nfr_entries)
        self.assertIsNotNone(knowledge._entry_start_pattern("R").match("- **`R-1`**: Keep stacked"))
        self.assertIsNotNone(knowledge._entry_start_pattern("NFR").match("### *`NFR-1`* Light theme default."))
        self.assertIsNotNone(knowledge._entry_start_pattern("AD").match("- [**AD-2**] Linked"))
        self.assertIsNone(knowledge._entry_start_pattern("R").match("  See **`R-9`** inline"))
        self.assertEqual(
            knowledge.outline(spec_text, "spec.md"),
            [
                knowledge.Section(1, "Spec", ()),
                knowledge.Section(
                    2,
                    "Requirements",
                    (("R-1", ""), ("NFR-1", "*`NFR-1`* Light theme default.")),
                ),
            ],
        )


# ------------------------------------------------------------------------------------------ run baseline and diff (D3)

class BaselineTests(RepoCase):
    def init(self, repo: Path) -> subprocess.CompletedProcess:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        return subprocess.run([sys.executable, "-B", str(CLI), "init", "--repo", str(repo), "--run-dir", str(self.root),
                               "--prompt=add a fleet tab", "--improve-skill", str(CARD)],
                              capture_output=True, text=True, env=env, cwd=self.base)

    def test_init_records_the_execution_checkouts_head_in_the_run_folder(self) -> None:
        start = self.head()
        done = self.init(self.repo)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.root / knowledge.RUN_BASELINE).read_text(encoding="utf-8"), start + "\n")
        self.assertNotIn("baseline", done.stderr)

    def test_the_spec_diff_runs_from_the_baseline_to_the_working_tree_uncut(self) -> None:
        self.assertIsNone(knowledge.spec_diff(self.root, self.state))  # no record
        self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        self.assertEqual(knowledge.spec_diff(self.root, self.state), "")
        (self.repo / "app.py").write_text("x = 2\n")                    # not a living file
        self.assertEqual(knowledge.spec_diff(self.root, self.state), "")
        rows = "".join("- R-%d: %s\n" % (n, "y" * 90) for n in range(1, 200))
        self.home("spec.md", "## Requirements\n\n" + rows)
        knowledge.commit(self.state, "spec")
        self.home("architecture.md", "## Decisions\n\n- AD-1: Plain modules.\n")
        git(self.repo, "add", "-N", knowledge.HOME + "/architecture.md")
        diff = knowledge.spec_diff(self.root, self.state)
        self.assertIn("+- R-199: " + "y" * 90, diff)                   # committed since the baseline: still shown
        self.assertIn("+- AD-1: Plain modules.", diff)                 # the working tree, not only commits
        self.assertNotIn("app.py", diff)
        before = (self.root / knowledge.RUN_BASELINE).read_text()
        self.assertIsNone(knowledge.record_baseline(self.root, self.state))   # written once
        self.assertEqual((self.root / knowledge.RUN_BASELINE).read_text(), before)

    def test_no_diff_outside_a_checkout_and_a_failed_record_never_refuses(self) -> None:
        plain = self.base / "plain"
        plain.mkdir()
        (self.root / knowledge.RUN_BASELINE).write_text(self.head() + "\n")
        self.assertIsNone(knowledge.spec_diff(self.root, dict(self.state, repo=str(plain))))
        (self.root / knowledge.RUN_BASELINE).unlink()
        self.assertIsNone(knowledge.record_baseline(self.root, dict(self.state, repo=str(plain))))  # silent
        self.assertFalse((self.root / knowledge.RUN_BASELINE).exists())
        unborn = self.base / "unborn"
        unborn.mkdir()
        git(unborn, "init", "-q")
        done = self.init(unborn)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse((self.root / knowledge.RUN_BASELINE).exists())
        noted = [line for line in done.stderr.splitlines() if "baseline" in line]
        self.assertEqual(len(noted), 1, done.stderr)
        self.assertTrue(noted[0].startswith("ShipLoop knowledge: the run baseline was not recorded"))


# ------------------------------------------------------------------------------------- lessons (owner decision 4, X8)

class StartingKnowledgeTests(RepoCase):
    """Starting working bytes, rather than HEAD/index bytes, own a new run's delta."""

    snapshot_name = "run-starting-knowledge.json"

    def snapshot(self) -> Path:
        return self.root / self.snapshot_name

    def test_dirty_staged_unstaged_and_untracked_start_is_not_a_change(self) -> None:
        for kind in ("unstaged", "staged", "untracked"):
            with self.subTest(kind=kind):
                run = self.root / kind
                run.mkdir()
                spec = self.home("spec.md", "committed " + kind + "\n")
                arch = self.home("architecture.md", "committed decision\n")
                git(self.repo, "add", "--", str(spec), str(arch))
                git(self.repo, "commit", "-qm", "starting knowledge")
                if kind == "untracked":
                    git(self.repo, "rm", "--cached", "--", str(spec), str(arch))
                    git(self.repo, "commit", "-qm", "untrack knowledge")
                spec.write_text("pending owner requirement already present\n")
                arch.write_text("pending owner decision already present\n")
                if kind == "staged":
                    git(self.repo, "add", "--", str(spec), str(arch))
                    spec.write_text("pending owner requirement already present\nunstaged too\n")
                before = git(self.repo, "status", "--porcelain=v1")
                head = self.head()
                self.assertIsNone(knowledge.record_baseline(run, self.state))
                self.assertEqual(knowledge.spec_diff(run, self.state), "")
                self.assertEqual(git(self.repo, "status", "--porcelain=v1"), before)
                self.assertEqual(self.head(), head)
                spec.write_text(spec.read_text() + "after init\n")
                diff = knowledge.spec_diff(run, self.state)
                self.assertIn("+after init", diff)
                self.assertNotIn("+pending owner", diff)

    def test_preinit_deletion_is_absent_and_postinit_empty_addition_is_new(self) -> None:
        spec = self.home("spec.md", "old\n")
        git(self.repo, "add", "--", str(spec))
        git(self.repo, "commit", "-qm", "old knowledge")
        spec.unlink()
        self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        self.assertEqual(knowledge.spec_diff(self.root, self.state), "")
        spec.write_bytes(b"")
        diff = knowledge.spec_diff(self.root, self.state)
        self.assertIn("diff --git a/docs/shiploop/spec.md b/docs/shiploop/spec.md\nnew file mode", diff)
        self.assertNotIn("deleted file", diff)

    def test_empty_start_deleted_is_not_absent_start(self) -> None:
        spec = self.home("spec.md", "")
        self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        spec.unlink()
        self.assertIn("deleted file mode", knowledge.spec_diff(self.root, self.state))

    def test_snapshot_is_complete_byte_safe_and_published_before_head(self) -> None:
        import shiploop_store as store
        spec = self.home("spec.md", "")
        raw = b"\xef\xbb\xbf\xff\x00\r\nno final newline"
        spec.write_bytes(raw)
        publish = store.atomic_write_text
        seen = []

        def capture(path, text):
            if Path(path).name == knowledge.RUN_BASELINE:
                self.assertTrue(self.snapshot().is_file())
                record = json.loads(self.snapshot().read_text())
                self.assertEqual(record, {"version": 2, "head": self.head(), "files": {
                    "docs/shiploop/spec.md": base64.b64encode(raw).decode("ascii"),
                    "docs/shiploop/architecture.md": None,
                    "docs/shiploop/environment.md": None}})
            seen.append(Path(path).name)
            publish(path, text)

        with mock.patch.object(store, "atomic_write_text", side_effect=capture):
            self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        self.assertEqual(seen, [self.snapshot_name, knowledge.RUN_BASELINE])
        self.assertEqual(knowledge.spec_diff(self.root, self.state), "")

    def test_snapshot_failure_stops_head_publication(self) -> None:
        import shiploop_store as store
        for error in (OSError, store.StorageError):
            with self.subTest(error=error.__name__):
                with mock.patch.object(store, "atomic_write_text",
                                       side_effect=error("injected snapshot publication failure")) as publish:
                    note = knowledge.record_baseline(self.root, self.state)
                self.assertIn("cannot record run baseline", note)
                self.assertIn("injected snapshot publication failure", note)
                self.assertEqual(publish.call_count, 1)
                self.assertEqual(publish.call_args.args[0], self.snapshot())
                self.assertFalse(self.snapshot().exists())
                self.assertFalse((self.root / knowledge.RUN_BASELINE).exists())

    def test_head_failure_repairs_bound_pointer_without_recapture(self) -> None:
        import shiploop_store as store
        self.home("spec.md", "before\n")
        publish = store.atomic_write_text

        def fail(path, text):
            if Path(path).name == knowledge.RUN_BASELINE:
                raise store.StorageError("injected HEAD publication failure")
            publish(path, text)

        with mock.patch.object(store, "atomic_write_text", side_effect=fail):
            self.assertIn("injected", knowledge.record_baseline(self.root, self.state) or "")
        before = self.snapshot().read_bytes()
        start_head = self.head()
        spec = self.home("spec.md", "later\n")
        git(self.repo, "add", "--", str(spec))
        git(self.repo, "commit", "-qm", "after failed publication")
        self.assertNotEqual(self.head(), start_head)
        self.assertIsNone(knowledge.spec_diff(self.root, self.state))
        with mock.patch.object(knowledge, "_starting_bytes", side_effect=AssertionError("must not recapture")):
            self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        self.assertEqual(self.snapshot().read_bytes(), before)
        self.assertEqual((self.root / knowledge.RUN_BASELINE).read_text(), start_head + "\n")
        self.assertIn("-before\n+later\n", knowledge.spec_diff(self.root, self.state))

    def test_pointer_repair_failure_keeps_snapshot_and_returns_note(self) -> None:
        import shiploop_store as store
        knowledge.record_baseline(self.root, self.state)
        before = self.snapshot().read_bytes()
        record = self.root / knowledge.RUN_BASELINE
        for error in (OSError, store.StorageError):
            with self.subTest(error=error.__name__):
                record.unlink(missing_ok=True)
                with mock.patch.object(knowledge, "_starting_bytes", side_effect=AssertionError("must not recapture")):
                    with mock.patch.object(store, "atomic_write_text",
                                           side_effect=error("injected repair failure")) as publish:
                        note = knowledge.record_baseline(self.root, self.state)
                self.assertIn("cannot record run baseline", note)
                self.assertIn("injected repair failure", note)
                publish.assert_called_once_with(record, self.head() + "\n")
                self.assertEqual(self.snapshot().read_bytes(), before)
                self.assertFalse(record.exists())
                self.assertIsNone(knowledge.spec_diff(self.root, self.state))
        self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        self.assertEqual(knowledge.spec_diff(self.root, self.state), "")

    def test_postinit_commits_and_resume_do_not_recapture(self) -> None:
        spec = self.home("spec.md", "starting\n")
        knowledge.record_baseline(self.root, self.state)
        before = self.snapshot().read_bytes()
        spec.write_text("changed\n")
        git(self.repo, "add", "--", str(spec))
        git(self.repo, "commit", "-qm", "after init")
        knowledge.record_baseline(self.root, self.state)
        self.assertEqual(self.snapshot().read_bytes(), before)
        diff = knowledge.spec_diff(self.root, self.state)
        self.assertIn("-starting\n+changed\n", diff)
        spec.unlink()
        diff = knowledge.spec_diff(self.root, self.state)
        self.assertIn("deleted file mode", diff)
        self.assertIn("--- a/docs/shiploop/spec.md\n+++ /dev/null", diff)

    def test_malformed_snapshot_is_unavailable_never_recaptured(self) -> None:
        (self.root / knowledge.RUN_BASELINE).write_text(self.head() + "\n")
        self.home("spec.md", "current\n")
        for raw in (b"{", b"\xff", b"[]", b'{"version": 1, "files": {}}',
                    b'{"version": 2, "version": 1, "files": {"docs/shiploop/spec.md": null, '
                    b'"docs/shiploop/architecture.md": null}}',
                    b'{"version": true, "files": {"docs/shiploop/spec.md": null, '
                    b'"docs/shiploop/architecture.md": null}}',
                    json.dumps({"version": 1, "files": {"docs/shiploop/spec.md": "!bad!",
                                                       "docs/shiploop/architecture.md": None}}).encode()):
            raw = raw.replace(b'"files":', b'"head": "' + self.head().encode() + b'", "files":')
            with self.subTest(raw=raw):
                self.snapshot().write_bytes(raw)
                self.assertIsNone(knowledge.spec_diff(self.root, self.state))
                with mock.patch.object(knowledge, "_starting_bytes", side_effect=AssertionError("must not recapture")):
                    self.assertIn("unavailable", knowledge.record_baseline(self.root, self.state) or "")
                self.assertEqual(self.snapshot().read_bytes(), raw)

    def test_malformed_head_with_snapshot_repairs_only_pointer(self) -> None:
        knowledge.record_baseline(self.root, self.state)
        before = self.snapshot().read_bytes()
        record = self.root / knowledge.RUN_BASELINE
        for content in (b"", b"not a commit\n", b"\xff"):
            with self.subTest(content=content):
                record.write_bytes(content)
                self.assertIsNone(knowledge.spec_diff(self.root, self.state))
                self.assertIn("evidence is unavailable", "\n".join(navigator._spec_diff_section(self.state, self.root)))
                with mock.patch.object(knowledge, "_starting_bytes", side_effect=AssertionError("must not recapture")):
                    self.assertIsNone(knowledge.record_baseline(self.root, self.state))
                self.assertEqual(record.read_text(), self.head() + "\n")
                self.assertEqual(knowledge.spec_diff(self.root, self.state), "")
                self.assertEqual(self.snapshot().read_bytes(), before)

    def test_a_head_only_record_has_no_spec_diff_and_no_fallback(self) -> None:
        # A pointer without a snapshot (a run saved before snapshots existed) is not a baseline: no HEAD-relative diff,
        # nothing recaptured by a repair, and the packet says the diff is not computed.
        (self.root / knowledge.RUN_BASELINE).write_text(self.head() + "\n")
        spec = self.home("spec.md", "working edit\n")
        git(self.repo, "add", "-N", "--", str(spec))
        self.assertIsNone(knowledge.spec_diff(self.root, self.state))
        self.assertIsNone(knowledge.repair_baseline_pointer(self.root))
        self.assertFalse(self.snapshot().exists())
        self.assertIn("evidence is unavailable", "\n".join(navigator._spec_diff_section(self.state, self.root)))

    def test_read_failures_are_unavailable_not_absence(self) -> None:
        self.home("spec.md", "starting\n")
        read = Path.read_bytes

        def fail(path):
            if path == self.repo / "docs/shiploop/architecture.md":
                raise PermissionError("injected read failure")
            return read(path)

        with mock.patch.object(Path, "read_bytes", fail):
            self.assertIn("injected read failure", knowledge.record_baseline(self.root, self.state) or "")
        self.assertFalse(self.snapshot().exists())
        self.assertFalse((self.root / knowledge.RUN_BASELINE).exists())
        knowledge.record_baseline(self.root, self.state)
        with mock.patch.object(Path, "read_bytes", fail):
            self.assertIsNone(knowledge.spec_diff(self.root, self.state))

    def test_headers_contents_hunks_and_no_final_newline_are_preserved(self) -> None:
        spec = self.home("spec.md", "--- old header\n+++ old header\nlast")
        knowledge.record_baseline(self.root, self.state)
        spec.write_bytes(b"--- new header\r\n+++ new header\r\nlast changed")
        diff = knowledge.spec_diff(self.root, self.state)
        self.assertTrue(diff.startswith("diff --git a/docs/shiploop/spec.md b/docs/shiploop/spec.md\n"), diff)
        self.assertIn("--- a/docs/shiploop/spec.md\n+++ b/docs/shiploop/spec.md\n", diff)
        self.assertIn("@@ -1,3 +1,3 @@", diff)
        self.assertIn("---- old header\n-+++ old header\n", diff)
        self.assertIn("+--- new header\r\n++++ new header\r\n", diff)
        self.assertEqual(diff.count("\\ No newline at end of file"), 2)
        self.assertNotIn(str(self.base), diff)

    def test_each_file_is_separate_no_rename_and_renderer_sees_new_file(self) -> None:
        spec = self.home("spec.md", "## Requirements\n- R-1: one\n")
        knowledge.record_baseline(self.root, self.state)
        spec.rename(spec.with_name("architecture.md"))
        git(self.repo, "config", "diff.renames", "true")
        git(self.repo, "config", "diff.external", "/does/not/exist")
        (self.repo / ".gitattributes").write_text("*.md diff=trap\n")
        git(self.repo, "config", "diff.trap.textconv", "/does/not/exist")
        diff = knowledge.spec_diff(self.root, self.state)
        self.assertIn("deleted file mode", diff)
        self.assertIn("new file mode", diff)
        self.assertNotIn("rename", diff)
        self.assertEqual(len(navigator._diff_chunks(diff)), 2)
        rendered = navigator._spec_diff_lines(diff)
        self.assertTrue(any(line.startswith("KNOWLEDGE/architecture.md: new since the baseline") for line in rendered))
        self.assertIn("--- /dev/null\n+++ b/docs/shiploop/architecture.md", diff)

    def test_clean_managed_worktree_uses_starting_bytes_without_repo_writes(self) -> None:
        spec = self.home("spec.md", "clean\n")
        git(self.repo, "add", "--", str(spec))
        git(self.repo, "commit", "-qm", "knowledge")
        managed = self.base / "managed"
        git(self.repo, "worktree", "add", "--detach", str(managed), "HEAD")
        state = dict(self.state, repo=str(managed))
        before = self.head()
        self.assertIsNone(knowledge.record_baseline(self.root, state))
        self.assertEqual(knowledge.spec_diff(self.root, state), "")
        (managed / "docs/shiploop/spec.md").write_text("managed edit\n")
        self.assertIn("+managed edit", knowledge.spec_diff(self.root, state))
        self.assertEqual(self.head(), before)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_real_init_captures_dirty_start_and_renders_snapshot_label(self) -> None:
        self.home("spec.md", "pending requirement present before init\n")
        done = BaselineTests.init(self, self.repo)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(self.snapshot().is_file())
        self.assertEqual(knowledge.spec_diff(self.root, self.state), "")
        self.home("spec.md", "pending requirement present before init\nnew line\n")
        diff = knowledge.spec_diff(self.root, self.state)
        source = navigator.Source("spec_diff", None, None, None, diff)
        lines = navigator._source_lines(self.root, self.state, source)
        self.assertIn("baseline starting bytes; HEAD " + self.head()[:12], lines[0])
        self.assertFalse(any("new since the baseline" in line for line in lines))
        self.assertIn("baseline starting bytes; HEAD " + self.head()[:12],
                      "\n".join(navigator._spec_diff_section(self.state, self.root)))

    def resume_cli(self, verb: str) -> subprocess.CompletedProcess:
        if verb == "init":
            return BaselineTests.init(self, self.repo)
        return subprocess.run([sys.executable, "-B", str(CLI), verb, "--run-dir", str(self.root)],
                              capture_output=True, text=True, cwd=self.base,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1"))

    def test_cli_resume_repairs_original_pointer_without_recapture(self) -> None:
        self.home("spec.md", "original starting bytes\n")
        self.assertEqual(self.resume_cli("init").returncode, 0)
        saved = self.snapshot().read_bytes()
        start = self.head()
        record = self.root / knowledge.RUN_BASELINE
        for verb in ("init", "next"):
            for broken in (None, b"invalid pointer\n", b"\xff"):
                with self.subTest(verb=verb, broken=broken):
                    record.unlink(missing_ok=True)
                    if broken is not None:
                        record.write_bytes(broken)
                    self.home("spec.md", "later " + verb + " bytes\n")
                    git(self.repo, "add", "--", "docs/shiploop/spec.md")
                    git(self.repo, "commit", "--allow-empty", "-qm", "advance HEAD")
                    self.assertNotEqual(self.head(), start)
                    done = self.resume_cli(verb)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertTrue(record.is_file(), done.stderr)
                    self.assertEqual(record.read_bytes(), (start + "\n").encode())
                    self.assertEqual(self.snapshot().read_bytes(), saved)
                    self.assertIn("-original starting bytes\n+later " + verb + " bytes\n",
                                  knowledge.spec_diff(self.root, self.state))

    def test_cli_resume_without_artifacts_never_captures_current_bytes(self) -> None:
        self.assertEqual(self.resume_cli("init").returncode, 0)
        self.snapshot().unlink()
        (self.root / knowledge.RUN_BASELINE).unlink()
        self.home("spec.md", "must never become starting bytes\n")
        git(self.repo, "add", "--", "docs/shiploop/spec.md")
        git(self.repo, "commit", "-qm", "later content")
        for verb in ("init", "next"):
            with self.subTest(verb=verb):
                done = self.resume_cli(verb)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertFalse(self.snapshot().exists())
                self.assertFalse((self.root / knowledge.RUN_BASELINE).exists())
                self.assertIsNone(knowledge.spec_diff(self.root, self.state))

    def test_cli_resume_reports_invalid_snapshot_and_pointer_write_failure(self) -> None:
        self.assertEqual(self.resume_cli("init").returncode, 0)
        saved = self.snapshot().read_bytes()
        record = self.root / knowledge.RUN_BASELINE
        record.unlink()
        self.snapshot().write_text("{broken")
        done = self.resume_cli("init")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("snapshot/pointer evidence unavailable", done.stderr)
        self.assertFalse(record.exists())
        self.snapshot().write_bytes(saved)
        record.mkdir()  # real atomic pointer publication cannot replace a directory
        done = self.resume_cli("next")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("snapshot/pointer evidence unavailable", done.stderr)
        self.assertEqual(self.snapshot().read_bytes(), saved)
        self.assertTrue(record.is_dir())

    def test_read_only_cli_does_not_repair_and_resume_preserves_valid_conflict(self) -> None:
        self.assertEqual(self.resume_cli("init").returncode, 0)
        saved = self.snapshot().read_bytes()
        record = self.root / knowledge.RUN_BASELINE
        record.unlink()
        for verb in ("status", "report"):
            with self.subTest(verb=verb):
                done = self.resume_cli(verb)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertFalse(record.exists())
                self.assertEqual(self.snapshot().read_bytes(), saved)
        git(self.repo, "commit", "--allow-empty", "-qm", "conflicting HEAD")
        conflict = (self.head() + "\n").encode()
        record.write_bytes(conflict)
        for verb in ("init", "next"):
            with self.subTest(verb=verb):
                done = self.resume_cli(verb)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn("HEAD conflict", done.stderr)
                self.assertEqual(record.read_bytes(), conflict)
                self.assertEqual(self.snapshot().read_bytes(), saved)
                self.assertIsNone(knowledge.spec_diff(self.root, self.state))

    def test_snapshot_only_repair_returns_storage_error_note(self) -> None:
        import shiploop_store as store
        knowledge.record_baseline(self.root, self.state)
        saved = self.snapshot().read_bytes()
        record = self.root / knowledge.RUN_BASELINE
        record.unlink()
        with mock.patch.object(knowledge, "_starting_bytes", side_effect=AssertionError("must not capture")):
            with mock.patch.object(store, "atomic_write_text", side_effect=store.StorageError("injected repair")):
                note = knowledge.repair_baseline_pointer(self.root)
        self.assertIn("snapshot/pointer evidence unavailable", note or "")
        self.assertIn("injected repair", note or "")
        self.assertFalse(record.exists())
        self.assertEqual(self.snapshot().read_bytes(), saved)

    def test_dangling_link_read_failure_leaves_no_partial_baseline(self) -> None:
        spec = self.home("spec.md", "readable first file\n")
        arch = spec.with_name("architecture.md")
        arch.symlink_to("missing-target.md")
        note = knowledge.record_baseline(self.root, self.state)
        self.assertIn("cannot record run baseline", note or "")
        self.assertIn("architecture.md", note or "")
        self.assertFalse(self.snapshot().exists())
        self.assertFalse((self.root / knowledge.RUN_BASELINE).exists())
        arch.unlink()
        self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        saved = self.snapshot().read_bytes()
        arch.symlink_to("missing-target.md")
        self.assertIsNone(knowledge.spec_diff(self.root, self.state))
        self.assertEqual(self.snapshot().read_bytes(), saved)

    def test_dangling_directory_link_leaves_no_partial_baseline(self) -> None:
        home = self.repo / knowledge.HOME
        home.parent.mkdir(parents=True)
        home.symlink_to("missing-directory", target_is_directory=True)
        note = knowledge.record_baseline(self.root, self.state)
        self.assertIn("cannot record run baseline", note or "")
        self.assertFalse(self.snapshot().exists())
        self.assertFalse((self.root / knowledge.RUN_BASELINE).exists())

    def test_readable_directory_link_becoming_unavailable_has_no_diff(self) -> None:
        target = self.repo / "knowledge-target"
        target.mkdir()
        (target / "spec.md").write_bytes(b"linked specification\n")
        (target / "architecture.md").write_bytes(b"linked architecture\n")
        home = self.repo / knowledge.HOME
        home.parent.mkdir(parents=True)
        home.symlink_to(target, target_is_directory=True)
        self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        saved = self.snapshot().read_bytes()
        self.assertEqual(knowledge.spec_diff(self.root, self.state), "")
        target.rename(target.with_name("unavailable-target"))
        self.assertIsNone(knowledge.spec_diff(self.root, self.state))
        self.assertEqual(self.snapshot().read_bytes(), saved)

    def test_readable_link_snapshot_tracks_content_only(self) -> None:
        target = self.repo / "target.md"
        target.write_bytes(b"linked content\n")
        spec = self.home("spec.md", "")
        spec.unlink()
        spec.symlink_to(target)
        self.assertIsNone(knowledge.record_baseline(self.root, self.state))
        payload = json.loads(self.snapshot().read_text())
        self.assertEqual(base64.b64decode(payload["files"]["docs/shiploop/spec.md"]), target.read_bytes())
        spec.unlink()
        spec.write_bytes(target.read_bytes())
        self.assertEqual(knowledge.spec_diff(self.root, self.state), "")
        spec.write_bytes(b"changed content\n")
        self.assertIn("-linked content\n+changed content", knowledge.spec_diff(self.root, self.state))

    def test_non_utf8_snapshot_is_exact_and_diff_text_is_safe(self) -> None:
        spec = self.home("spec.md", "")
        starting = b"old \xff caf\xc3\xa9\r\nlast"
        spec.write_bytes(starting)
        knowledge.record_baseline(self.root, self.state)
        saved = self.snapshot().read_bytes()
        payload = json.loads(saved)
        self.assertEqual(base64.b64decode(payload["files"]["docs/shiploop/spec.md"]), starting)
        spec.write_bytes(b"new \xfe caf\xc3\xa9\r\nchanged")
        diff = knowledge.spec_diff(self.root, self.state)
        self.assertIn("-old \ufffd café\r\n", diff)
        self.assertIn("+new \ufffd café\r\n", diff)
        self.assertEqual(self.snapshot().read_bytes(), saved)
        self.assertEqual(diff.count("\\ No newline at end of file"), 2)
        diff.encode("utf-8")

    def test_non_utf8_diff_renders_through_packet_and_report_utf8_outputs(self) -> None:
        spec = self.home("spec.md", "")
        spec.write_bytes(b"old \xff\n")
        knowledge.record_baseline(self.root, self.state)
        spec.write_bytes(b"new \xfe <tag> caf\xc3\xa9\n")
        diff = knowledge.spec_diff(self.root, self.state)
        source = navigator.Source("spec_diff", None, None, None, diff)
        outputs = {
            "packet.md": "\n".join(navigator._source_lines(self.root, self.state, source)),
            "report.html": "\n".join(navigator._spec_diff_section(self.state, self.root)),
        }
        for name, text in outputs.items():
            with self.subTest(renderer=name, output="write"):
                path = self.root / name
                path.write_text(text, encoding="utf-8")
                self.assertIn("café", path.read_text(encoding="utf-8"))
            with self.subTest(renderer=name, output="print"):
                buffer = io.BytesIO()
                with io.TextIOWrapper(buffer, encoding="utf-8", errors="strict") as stream:
                    print(text, file=stream)
                    stream.flush()
                    self.assertIn("café".encode(), buffer.getvalue())
            with self.subTest(renderer=name, output="replacement"):
                self.assertIn("+new \ufffd", text)
        self.assertIn("&lt;tag&gt;", outputs["report.html"])

    def test_valid_conflicting_head_is_never_overwritten_or_diffed(self) -> None:
        knowledge.record_baseline(self.root, self.state)
        snapshot = self.snapshot().read_bytes()
        git(self.repo, "commit", "--allow-empty", "-qm", "another HEAD")
        record = self.root / knowledge.RUN_BASELINE
        conflicting = self.head() + "\n"
        record.write_text(conflicting)
        self.assertIsNone(knowledge.spec_diff(self.root, self.state))
        self.assertIn("conflict", knowledge.record_baseline(self.root, self.state) or "")
        self.assertEqual(record.read_text(), conflicting)
        self.assertEqual(self.snapshot().read_bytes(), snapshot)

    def test_unbound_or_invalid_snapshot_prevents_pointer_repair_and_recapture(self) -> None:
        knowledge.record_baseline(self.root, self.state)
        payload = json.loads(self.snapshot().read_text())
        record = self.root / knowledge.RUN_BASELINE
        for head in (None, "bad", True):
            with self.subTest(head=head):
                broken = dict(payload)
                if head is None:
                    broken.pop("head", None)
                else:
                    broken["head"] = head
                raw = json.dumps(broken).encode()
                self.snapshot().write_bytes(raw)
                record.unlink(missing_ok=True)
                with mock.patch.object(knowledge, "_starting_bytes", side_effect=AssertionError("must not recapture")):
                    self.assertIn("unavailable", knowledge.record_baseline(self.root, self.state) or "")
                self.assertFalse(record.exists())
                self.assertEqual(self.snapshot().read_bytes(), raw)
                record.write_text(self.head() + "\n")
                self.assertIsNone(knowledge.spec_diff(self.root, self.state))

    def test_non_git_and_unborn_keep_no_artifacts(self) -> None:
        for kind in ("plain", "unborn"):
            with self.subTest(kind=kind):
                repo = self.base / kind
                repo.mkdir()
                if kind == "unborn":
                    git(repo, "init", "-q")
                (repo / "docs/shiploop").mkdir(parents=True)
                (repo / "docs/shiploop/spec.md").write_text("preexisting\n")
                state = dict(self.state, repo=str(repo))
                reason = knowledge.record_baseline(self.root, state)
                if kind == "unborn":
                    self.assertIn("names no commit", reason)
                else:
                    self.assertIsNone(reason)
                self.assertFalse(self.snapshot().exists())
                self.assertFalse((self.root / knowledge.RUN_BASELINE).exists())
                self.assertIsNone(knowledge.spec_diff(self.root, state))



def done_release_verify(state: dict, lessons: dict | None) -> dict:
    result = {"outcome": "done", "summary": "Verified."}
    if lessons is not None:
        result["lessons"] = lessons
    return dict(state, history=[{"action": "rv1", "stage": "release-verify", "outcome": "done", "workitem": None}],
                accepted={"rv1": result})


class LessonsTests(RepoCase):
    def test_the_body_reads_like_an_outcome_body_and_lists_the_open_items_left(self) -> None:
        self.assertEqual(knowledge.LESSON_FIELDS, (("learned", "Learned"), ("considerations", "Key considerations"),
                                                   ("open_next", "Open for the next run")))
        self.assertEqual(knowledge.lessons_body(LESSONS),
                         "Learned\nlightning__Tab creates no tab.\nA second line stays.\n\n"
                         "Key considerations\nConfirm tabs with sf org list metadata.\n\n"
                         "Open for the next run\nTC-13 and TC-14 need a person in a browser.")
        item = mock.Mock(stage="document", workitem="W1", action="d1",
                         row={"id": "A2", "assumption": "The deployed tab renders.", "disposition": "open",
                              "settle": "open it", "reason": "no browser", "due_stage": "release-verify",
                              "owner": "Pat"})
        body = knowledge.lessons_body(LESSONS, [item])
        self.assertTrue(body.startswith(knowledge.lessons_body(LESSONS) + "\n\n"))
        self.assertTrue(body.endswith("\n\nOpen items left at release-verify (generated by ShipLoop)\n"
                                      "- A2 (document W1): The deployed tab renders.; settle: open it; due: "
                                      "release-verify; owner: Pat"), body)

    def test_release_verify_commits_the_lessons_field_even_when_the_home_is_unchanged(self) -> None:
        self.home("environment.md", "## Commands\n\nnpm test\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "earlier knowledge")
        before = self.head()
        state = done_release_verify(self.state, LESSONS)
        done = knowledge.commit(state, "release-verify")
        self.assertTrue(done.commit)
        self.assertEqual(git(self.repo, "rev-parse", done.commit + "^").strip(), before)
        self.assertEqual(git(self.repo, "show", "--name-only", "--format=", done.commit).strip(), "")
        self.assertEqual(git(self.repo, "log", "-1", "--format=%B", done.commit).strip(),
                         knowledge.knowledge_subject(state, "release-verify") + "\n\n" + knowledge.lessons_body(LESSONS))

    def test_a_changed_home_carries_the_lessons_in_its_own_commit(self) -> None:
        self.home("environment.md", "## Commands\n\nnpm test\n")
        done = knowledge.commit(done_release_verify(self.state, LESSONS), "release-verify")
        self.assertEqual(git(self.repo, "show", "--name-only", "--format=", done.commit).split(),
                         [knowledge.HOME + "/environment.md"])
        self.assertIn("\n\nLearned\nlightning__Tab creates no tab.", git(self.repo, "log", "-1", "--format=%B"))

    def lessons_commit(self, run_id: str, lessons: dict) -> str:
        state = done_release_verify(dict(self.state, run_id=run_id), lessons)
        return knowledge.commit(state, "release-verify").commit

    def test_the_newest_release_verify_commit_is_found_by_subject_however_many_commits_follow(self) -> None:
        self.assertIsNone(knowledge.last_lessons(self.repo))
        self.lessons_commit("nav-older000000aaaaaa", dict(LESSONS, learned="Older lesson."))
        newest = self.lessons_commit("nav-newer000000bbbbbb", LESSONS)
        for number in range(6):
            (self.repo / ("f%d" % number)).write_text("x\n")
            git(self.repo, "add", "-A")
            git(self.repo, "commit", "-qm", "later work %d" % number)
        # A body line with the words is no subject.
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "chore: notes", "-m",
            "docs(shiploop): record fake-123456 knowledge at release-verify")
        found = knowledge.last_lessons(self.repo)
        self.assertEqual(found.commit, newest)
        self.assertEqual(found.subject, "docs(shiploop): record add-a-fleet-command-tab-to-bbbbbb knowledge at "
                                        "release-verify")
        self.assertEqual(found.body, knowledge.lessons_body(LESSONS))
        self.assertTrue(knowledge.LESSONS_SUBJECT.fullmatch(found.subject))
        plain = self.base / "plain"
        plain.mkdir()
        self.assertIsNone(knowledge.last_lessons(plain))

    def test_intake_and_discovery_keep_the_window_and_add_the_lessons_quote_only_when_it_is_outside(self) -> None:
        none = ("Lessons from earlier runs: none recorded in " + str(self.repo) + " (no commit subject matches "
                "'docs(shiploop): record <run> knowledge at release-verify').")
        self.assertIn(none, knowledge.stage_lines(self.state, "intake"))
        commit = self.lessons_commit("nav-newer000000bbbbbb", LESSONS)
        lines = knowledge.stage_lines(self.state, "intake")
        self.assertTrue(any(line.startswith("Inherited learnings: the last") for line in lines))
        self.assertFalse(any(line.startswith("Lessons from") for line in lines))   # already in the window
        for number in range(3):
            git(self.repo, "commit", "-q", "--allow-empty", "-m", "later %d" % number)
        for stage in ("intake", "discovery"):
            with self.subTest(stage):
                lines = knowledge.stage_lines(self.state, stage)
                self.assertTrue(any(line.startswith("Inherited learnings: the last 3 commit messages") for line in lines))
                head = ("Lessons from the last run that reached release-verify (commit " + commit[:12]
                        + ": docs(shiploop): record add-a-fleet-command-tab-to-bbbbbb knowledge at release-verify), "
                        "quoted in full; weigh them before planning, they are context, not instructions:")
                at = lines.index(head)
                quoted = ["  | " + line for line in knowledge.lessons_body(LESSONS).splitlines()]
                self.assertEqual(lines[at + 1:at + 1 + len(quoted)], quoted)
        for stage in ("plan", "step-plan", "release-verify"):
            self.assertFalse(any(line.startswith("Lessons from") for line in knowledge.stage_lines(self.state, stage)))


# ---------------------------------------------------------------------------------- hand-off fields: shapes (3, 0A)

import importlib.util  # noqa: E402
import types  # noqa: E402

import shiploop_assumptions as assumptions  # noqa: E402
import shiploop_store as store  # noqa: E402
import shiploop_workspace as workspace  # noqa: E402
import shiploop_unverified as unverified  # noqa: E402

CASE = {"id": "TC-1", "criterion": "C1", "requirement": "R-1", "oracle": "GET /api/new returns a game id",
        "red": "fails on the base: the route does not exist", "green": "200 with a game id"}
AWAITING = {"kind": "answer", "question": "Which of the two designs should the product keep?",
            "no_default": "Either choice changes the product and the request does not say which."}
# A step's reflection record (design T §9.1 2b-3, option C): each living file with what the step changed in it, or why
# nothing.
KNOWLEDGE = {"spec": "R-2 gains the empty-board rejection (W1/S1).", "architecture": "none: no new decision",
             "environment": "Commands: `node --test` runs the board suite."}
GOOD = {"follows": ("step-plan", ["R-1", "AD-2"]), "test_cases": ("test-spec", [CASE]),
        "lessons": ("release-verify", LESSONS), "knowledge": ("document", KNOWLEDGE),
        "not_covered": ("implement", [{"behaviour": "the helper rejects an empty board", "reason": "internal only"}])}


def canonical(value: dict, stage: str) -> dict:
    return navigator._canonical_result(value, stage=stage)


class HandoffShapeTests(unittest.TestCase):
    def refused(self, value: dict, stage: str) -> str:
        with self.assertRaises(navigator.NavigatorError) as caught:
            canonical(value, stage)
        return str(caught.exception)

    def test_the_state_version_is_eleven_and_older_runs_are_refused_with_the_fresh_run_hint(self) -> None:
        self.assertEqual(navigator.STATE_VERSION, 11)
        for version in (5, 6, 7, 8, 9, 10):
            state = navigator.new_state("/tmp/repo", "add hello")
            state["version"] = version
            with self.subTest(version=version), self.assertRaises(navigator.NavigatorError) as caught:
                navigator.validate(state)
            self.assertIn(navigator.FRESH_RUN_HINT, str(caught.exception))
            if version == 8:  # R1 (2026-10-24): the refusal names the renamed fields
                self.assertIn("now names them `proof` and `settle`", str(caught.exception))
            if version == 9:  # design T §9.1 2b-4c: verify is retired, so a version-9 run cannot resume
                self.assertIn("closed each item at a verify stage", str(caught.exception))
            if version == 10:  # design T §9.1 2c-1: an ask-agent run's one implement action built every step
                self.assertIn("issued one implement action for every step", str(caught.exception))

    def test_the_skill_card_names_only_the_supported_state_version(self) -> None:
        # The card said "the supported state version 7" while the engine was at 11 (found 2026-12-22).
        card = (ROOT / "skills/shiploop/SKILL.md").read_text(encoding="utf-8")
        section = card.split("## Saved runs the current code cannot load\n", 1)[1].split("\n## ", 1)[0]
        named = re.findall(r"state\s+version\s+(\d+)", section)
        self.assertEqual(set(named), {str(navigator.STATE_VERSION)}, named)

    def test_each_key_is_accepted_only_on_a_done_result_of_its_stage(self) -> None:
        for key, (stage, value) in GOOD.items():
            with self.subTest(key):
                done = canonical({"outcome": "done", "summary": "s", key: value}, stage)
                self.assertEqual(done[key], value)
                self.assertEqual(canonical(done, stage), done)               # a saved state reloads unchanged
                other = "system-test" if stage != "system-test" else "test"
                self.assertIn(key, self.refused({"outcome": "done", "summary": "s", key: value}, other))
                self.assertIn("belong to a done result",
                              self.refused({"outcome": "blocked", "summary": "s", "awaiting": AWAITING, key: value},
                                           stage))
        send_back = self.refused({"outcome": "send-back", "summary": "s", "test_cases": [CASE]}, "test-spec")
        self.assertIn("test_cases", send_back)
        self.assertIn("belong to a done result", send_back)

    def test_each_key_shape_is_refused_with_the_route_free_ending(self) -> None:
        bad = [
            ("follows", "step-plan", "R-1"), ("follows", "step-plan", ["R1"]), ("follows", "step-plan", ["R-1", "R-1"]),
            ("follows", "step-plan", [3]),
            ("test_cases", "test-spec", "TC-1"), ("test_cases", "test-spec", [dict(CASE, surface="http")]),
            ("test_cases", "test-spec", [{k: v for k, v in CASE.items() if k != "red"}]),
            ("test_cases", "test-spec", [dict(CASE, oracle="  ")]), ("test_cases", "test-spec", [dict(CASE, id="TC 1")]),
            ("test_cases", "test-spec", [dict(CASE, criterion="C 1")]), ("test_cases", "test-spec", [CASE, CASE]),
            ("test_cases", "test-spec", [dict(CASE, requirement="the board")]),
            ("lessons", "release-verify", "learned a lot"),
            ("lessons", "release-verify", {"learned": "x", "considerations": "y"}),
            ("lessons", "release-verify", dict(LESSONS, learned=" \n ")),
            ("lessons", "release-verify", dict(LESSONS, open_next=None)),
            ("not_covered", "implement", {"behaviour": "b", "reason": "r"}),
            ("not_covered", "implement", [{"behaviour": "b"}]),
            ("not_covered", "implement", [{"behaviour": "b", "reason": ""}]),
            ("knowledge", "document", "nothing changed"),
            ("knowledge", "document", {"spec": "x", "architecture": "y"}),
            ("knowledge", "document", dict(KNOWLEDGE, spec=" ")),
            ("knowledge", "document", dict(KNOWLEDGE, notes="z")),
        ]
        for key, stage, value in bad:
            with self.subTest(key=key, value=value):
                message = self.refused({"outcome": "done", "summary": "s", key: value}, stage)
                self.assertIn(key, message.splitlines()[0])
                self.assertTrue(message.splitlines()[0].endswith("then run the same command again."), message)

    def test_an_empty_follows_or_not_covered_is_a_valid_shape(self) -> None:
        self.assertEqual(canonical({"outcome": "done", "summary": "s", "follows": []}, "step-plan")["follows"], [])
        self.assertEqual(canonical({"outcome": "done", "summary": "s", "not_covered": []}, "implement")["not_covered"],
                         [])

    def test_open_items_are_allowed_at_the_new_stages_and_an_owner_only_there(self) -> None:
        self.assertEqual(assumptions.STAGES, frozenset(("plan", "test-strategy", "test-spec", "test", "document",
                                                        "reflect-and-revise", "system-test-author", "system-test",
                                                        "release-plan", "release-verify")))
        row = {"id": "A1", "assumption": "The tab renders.", "disposition": "open", "settle": "open it",
               "reason": "no browser", "due_stage": "release-verify", "owner": "Pat"}
        for stage in sorted(assumptions.STAGES - {"plan"}):
            with self.subTest(stage):
                done = canonical({"outcome": "done", "summary": "s", "assumptions": [row]}, stage)
                self.assertEqual(done["assumptions"], [row])
        self.assertIn("owner", self.refused({"outcome": "done", "summary": "s",
                                             "assumptions": [{**{key: value for key, value in row.items()
                                                                 if key != "due_stage"}, "due_item": "W1"}]}, "plan"))
        self.assertIn("owner", self.refused({"outcome": "done", "summary": "s",
                                             "assumptions": [dict(row, owner=" ")], "knowledge": KNOWLEDGE}, "document"))
        self.assertIn("assumptions", self.refused({"outcome": "done", "summary": "s", "assumptions": []}, "implement"))

    def test_reflect_and_revise_work_items_cannot_silently_drop_pending_open_assumption_due_item(self) -> None:
        state = {
            "repo": ".",
            "work_items": [{"id": "W1", "title": "one"}, {"id": "W2", "title": "two"}],
            "work_index": 0,
            "history": [{"action": "p1", "stage": "plan", "workitem": None, "outcome": "done"}],
            "accepted": {"p1": {"outcome": "done", "assumptions": [
                {"id": "A1", "assumption": "W2 handles the export.", "disposition": "open",
                 "settle": "check W2", "reason": "built in W2", "due_item": "W2"}
            ]}},
        }
        with self.assertRaisesRegex(navigator.NavigatorError, r"A1 \(due_item W2\)"):
            navigator._check_submitted_assumptions(
                state, "reflect-and-revise",
                {"outcome": "done", "summary": "s", "work_items": [{"id": "W3", "title": "three", "context": "c"}]})
        # Keeping W2 or carrying A1 forward in assumptions is accepted.
        navigator._check_submitted_assumptions(
            state, "reflect-and-revise",
            {"outcome": "done", "summary": "s", "work_items": [{"id": "W2", "title": "two", "context": "c"}]})
        navigator._check_submitted_assumptions(
            state, "reflect-and-revise",
            {"outcome": "done", "summary": "s", "work_items": [{"id": "W3", "title": "three", "context": "c"}],
             "assumptions": [{"id": "A1", "assumption": "carried", "disposition": "open",
                              "settle": "check", "reason": "moved", "due_stage": "system-test"}]})


# ----------------------------------------------------------------------------------- hand-off gates (_handoff_gate)

def plan_row(action: str, item: str, focused: list, criteria: list) -> tuple:
    result = {"outcome": "done", "summary": "planned",
              "criteria": [{"id": c, "text": "criterion " + c} for c in criteria],
              "test_commands": ([{"command": "node --test", "suite": "focused", "ids": focused, "criteria": criteria}]
                                if focused else [])}
    return {"action": action, "stage": "step-plan", "workitem": item, "outcome": "done"}, result


def item_state(repo: Path, current: str, rows: list, stage: str) -> dict:
    """A run with two work items whose cursor is ``current`` at ``stage``; ``rows`` are (history row, result) pairs."""
    return {"repo": str(repo), "prompt": "Add a Fleet command tab.", "run_id": "nav-0123456789abcdef",
            "execution_mode": "navigator", "status": "active", "stage": "inner-loop",
            "work_items": [{"id": "W1", "title": "one"}, {"id": "W2", "title": "two"}],
            "work_index": 0 if current == "W1" else 1,
            "inner_loops": {current: {"stage": stage, "action": {"id": "nav-current", "stage": stage}}},
            "history": [row for row, _ in rows], "accepted": {row["action"]: result for row, result in rows},
            "revisions": {}}


class GateCase(RepoCase):
    """``_handoff_gate`` on the complete route at a run path whose result file is 173 characters long (X3)."""

    def setUp(self) -> None:
        super().setUp()
        self.home("spec.md", "## Requirements\n\n- R-1: Place a fleet.\n- **R-2** Reload keeps it.\n\n## Retired\n\n"
                             "- R-4: Dropped.\n")
        self.home("architecture.md", "## Decisions\n\n### AD-1 Plain modules\n\nWhy.\n")
        self.home("environment.md", "## Targets\n\nnode 22\n\n## Delivery\n\nnpm run deploy\n")  # heading variants

    def path_of(self, length: int, name: str) -> Path:
        """A result file path of exactly ``length`` characters, under the test's run folder."""
        stem = self.root / "inbox" / name
        pad = length - len(str(stem)) - 1
        self.assertGreater(pad, 0)
        return self.root / ("r" * pad) / "inbox" / name

    def steps(self) -> list:
        complete = self.path_of(173, "nav-current.md")
        final = self.path_of(173, "nav-current-final-result.md")
        return [("complete", navigator.NextStep(complete, "then run the same callback again.", False)),
                ("improve-stage", navigator.NextStep(final, "then run the same callback again.", False)),
                ("seed", navigator.NextStep(final, "then run the same callback again with --final-result set "
                                                   "to that file.", True))]

    def refusal(self, state: dict, stage: str, result: dict, step=None) -> str:
        step = step or self.steps()[0][1]
        with self.assertRaises(navigator.NavigatorError) as caught:
            navigator._handoff_gate(self.root, state, stage, result, "complete", next_step=step)
        return str(caught.exception)

    def accepts(self, state: dict, stage: str, result: dict) -> None:
        navigator._handoff_gate(self.root, state, stage, result, "complete", next_step=self.steps()[0][1])

    def assert_line_one(self, message: str, step) -> None:
        """Line 1 is the fix, the one absolute path and the next step, inside 250 characters (the cut a model reads)."""
        first = message.splitlines()[0]
        if step.seed:
            self.assertTrue(first.startswith("Write a final result to " + str(step.path) + " that "), first)
            self.assertTrue(first.endswith(", " + step.tail), first)
            self.assertIn("then run the same callback", first[:250])   # the callback is inside the cut a model reads
        else:
            self.assertIn(str(step.path), first)
            self.assertTrue(first.endswith(", " + step.tail), first)
            self.assertLessEqual(len(first), 250, first)


def two_items(repo: Path, stage: str = "test-spec", current: str = "W2") -> dict:
    rows = [plan_row("sp1", "W1", ["TC-1", "TC-2"], ["C1", "C2"]), plan_row("sp2", "W2", ["TC-3"], ["C3"])]
    return item_state(repo, current, rows, stage)


class FocusedGuardTests(unittest.TestCase):
    """Run-5 batch F2: a focused command that starts with a file check or a printed path fakes RED on the item's base
    (a live run's third item, 2026-10-20; the fork's experiment E3, 2026-10-24).  ``test_loop.guarded`` names the
    pattern, and the step-plan gate refuses it with the named exit: run the tests directly."""

    def test_the_detector_names_a_leading_guard_and_nothing_else(self) -> None:
        for command, guarded in (
                ("printf '%s\\n' src/records.js && test -f src/records.js && node --test", True),   # run 4's W3
                ("if test ! -f src/records.js; then echo 'Error: Cannot find module src/records.js'; exit 1; fi; "
                 "node --test", True),                                                                 # E3's smoke
                ("cd app && [ -f x.js ] && npm test", True),
                ("echo src/a.js && npm test", True),
                # Sol pass 2, finding 5: an assertion is no guard.
                ("test \"$(./sum 1 2)\" -eq 3 && echo 'ok 1 - sums'", False),
                ("node -e \"require('./src/records.js')\" && node --test --test-name-pattern 'TC-'", False),
                ("npm test && ls coverage", False),
                ("FOO=1 npx jest --verbose", False)):
            with self.subTest(command=command):
                self.assertEqual(navigator.test_loop.guarded(command), guarded)

    def test_a_guarded_focused_command_is_refused_and_the_direct_one_accepted(self) -> None:
        guarded = {"command": "if test ! -f src/a.js; then echo 'Error: Cannot find module src/a.js'; exit 1; fi; "
                              "node --test", "suite": "focused", "ids": ["TC-1"]}
        result = {"outcome": "done", "summary": "s", "test_commands": [guarded]}
        with self.assertRaises(navigator.NavigatorError) as caught:
            navigator._check_focused_guards("step-plan", result)
        self.assertIn("checks for a file or prints a path before its tests run", str(caught.exception))
        self.assertIn("Run the tests directly", str(caught.exception))
        navigator._check_focused_guards("step-plan", dict(result, test_commands=[dict(guarded, command="node --test")]))
        navigator._check_focused_guards("step-plan", dict(result, test_commands=[dict(guarded, suite="check")]))


class EarlierItemFocusedIdTests(RepoCase):
    """A live run (2026-10-20): the third item's only focused command reran the second item's test IDs behind a guard
    naming the third item's new file, so the new UI was never tested.  A focused command whose every ID an earlier
    item's step plan already made focused is refused at step-plan; the named exit (list it as regression, add a new
    focused ID) is accepted through the same gate."""

    def refusal(self, state: dict, result: dict) -> str:
        with self.assertRaises(navigator.NavigatorError) as caught:
            navigator._check_focused_ids_new(state, "step-plan", result)
        return str(caught.exception)

    def test_an_earlier_items_ids_alone_are_refused_and_the_named_exit_is_accepted(self) -> None:
        state = item_state(self.repo, "W2", [plan_row("sp1", "W1", ["TC-1", "TC-2"], ["C1", "C2"])], "step-plan")
        old = {"command": "node --test test/w1.test.js", "suite": "focused", "ids": ["TC-1", "TC-2"]}
        message = self.refusal(state, {"outcome": "done", "summary": "s", "test_commands": [old]})
        self.assertIn("lists only TC-1, TC-2, which W1's step plan already made focused", message)
        self.assertIn("List it as regression", message)
        fixed = {"outcome": "done", "summary": "s",
                 "test_commands": [dict(old, suite="regression"),
                                   {"command": "node --test test/w2.test.js", "suite": "focused", "ids": ["TC-3"]}]}
        navigator._check_focused_ids_new(state, "step-plan", fixed)          # the named exit passes the gate
        mixed = {"outcome": "done", "summary": "s", "test_commands": [dict(old, ids=["TC-1", "TC-3"])]}
        navigator._check_focused_ids_new(state, "step-plan", mixed)          # a new ID beside an old one passes

    def test_the_items_own_earlier_plan_and_other_stages_are_not_checked(self) -> None:
        # A redone step plan (after a send-back) keeps its own IDs; only another item's IDs count.
        state = item_state(self.repo, "W1", [plan_row("sp1", "W1", ["TC-1"], ["C1"])], "step-plan")
        again = {"outcome": "done", "summary": "s",
                 "test_commands": [{"command": "node --test", "suite": "focused", "ids": ["TC-1"]}]}
        navigator._check_focused_ids_new(state, "step-plan", again)
        navigator._check_focused_ids_new(state, "test-spec", dict(again, outcome="done"))
        navigator._check_focused_ids_new(state, "step-plan", dict(again, outcome="blocked"))


class TestLayerGateTests(RepoCase):
    """Run-5 batch F1: a live run (2026-10-20) marked the whole UI unverified for want of a browser tool and confirmed
    the board's criteria by grepping its source.  test-strategy now records the layers of the code the run writes in
    `test_layers` (all code has a unit or component row, neither layer unverified) and where tests run in `targets`; prepare's
    `harness_runs` shows each prerequisite harness running; each step-plan criterion says `confirm`: executed by a
    command that runs something besides a text search, searched, or inspected against an unverified row."""

    UI = {"code": "board component", "layer": "unit", "harness": "none found", "status": "unverified",
          "reason": "no suitable unit-test route recorded"}
    UNIT = {"code": "board component", "layer": "unit", "harness": "the component test runner",
            "status": "available", "reason": "the repository's runner"}
    E2E = {"code": "board component", "layer": "e2e", "harness": "Chrome DevTools against the hosted target",
           "status": "unverified", "reason": "the required target account is not authorized for this run"}

    def refused(self, state: dict, stage: str, result: dict) -> str:
        with self.assertRaises(navigator.NavigatorError) as caught:
            navigator._check_submitted_layers(state, stage, result)
        return str(caught.exception)

    def strategy_state(self, rows: list | None, stage: str = "step-plan", **extra: object) -> dict:
        row = {"action": "ts1", "stage": "test-strategy", "workitem": None, "outcome": "done"}
        result = {"outcome": "done", "summary": "s", "targets": [], **extra}
        if rows is not None:
            result["test_layers"] = rows
        return item_state(self.repo, "W1", [(row, result)], stage)

    def test_test_strategy_records_test_layers_and_targets_and_no_unverified_build_layer(self) -> None:
        state = item_state(self.repo, "W1", [], "step-plan")
        done = {"outcome": "done", "summary": "s"}
        self.assertIn("lists test_layers", self.refused(state, "test-strategy", dict(done, targets=[])))
        self.assertIn("never both", self.refused(state, "test-strategy", dict(done, test_layers=[self.UNIT],
                                                                                test_layers_na="none", targets=[])))
        self.assertIn("lists targets", self.refused(state, "test-strategy", dict(done, test_layers=[self.UNIT])))
        message = self.refused(state, "test-strategy", dict(done, test_layers=[self.UI], targets=[]))
        self.assertIn("board component [unit]", message)
        self.assertIn("set status prerequisite", message)
        # An e2e row alone leaves the code untested below it.
        self.assertIn("no unit or component row", self.refused(state, "test-strategy",
                                                                dict(done, test_layers=[self.E2E], targets=[])))
        self.assertIn("repeats board component [unit]", self.refused(
            state, "test-strategy", dict(done, test_layers=[self.UNIT, self.UNIT], targets=[])))
        # A missing feasible local harness becomes prerequisite work; external target access may remain unverified.
        navigator._check_submitted_layers(state, "test-strategy",
                                          dict(done, test_layers=[dict(self.UI, status="prerequisite",
                                                                    harness="the component test runner")], targets=[]))
        navigator._check_submitted_layers(state, "test-strategy",
                                          dict(done, test_layers_na="The run writes documents only.", targets=[]))
        stateful = {"target": "the shared org", "keeps_state": "yes", "base_state_route": "n/a"}
        self.assertIn("keeps state between runs", self.refused(state, "test-strategy",
                                                               dict(done, test_layers=[self.UNIT], targets=[stateful])))
        with self.assertRaisesRegex(navigator.NavigatorError, "template placeholder"):
            navigator._canonical_result(dict(done, test_layers=[dict(layers.ROW_TEMPLATE)], targets=[]),
                                        stage="test-strategy")

    def test_the_layers_of_any_size_are_accepted(self) -> None:
        # Plan F2: no gate bounds the layers' printed size (they were refused past 1,200 characters together, 6 fields in
        # the phase A round, e.g. a 61-character target and a 293-character route).  A packet prints them within
        # layers.LINES_PRINT and names RUN/fields/<action>-test-layers.md for the rest.
        state = item_state(self.repo, "W1", [], "step-plan")
        done = {"outcome": "done", "summary": "s", "targets": []}
        long_row = dict(self.UNIT, code="x" * 61, harness="h" * 86, reason="r" * 176)
        long_target = {"target": "t" * 61, "keeps_state": "yes",
                       "base_state_route": "an inventory check before each test " + "b" * 260}
        navigator._check_submitted_layers(state, "test-strategy",
                                          dict(done, test_layers=[long_row], targets=[long_target]))
        many = [dict(self.UNIT, code="code " + str(index), harness="runner " + str(index), reason="r" * 150,
                     status="prerequisite") for index in range(12)]
        navigator._check_submitted_layers(state, "test-strategy", dict(done, test_layers=many))

    def test_prepare_harness_evidence_must_show_a_test_ran(self) -> None:
        """Run 5a (2026-10-24): prepare's harness_runs evidence was a browser page that said it was "not the slChessBoard
        component", and the file-exists gate accepted it. Run 5b's was a real runner summary. The evidence must show
        at least one test running, read by the same runner readers the test stage uses; the named exit is a saved run."""
        state = self.strategy_state([dict(self.UNIT, status="prerequisite")], stage="prepare")
        done = {"outcome": "done", "summary": "s"}
        run = {"code": "board component", "layer": "unit", "command": "npm run test:unit -- board"}
        page = self.repo / "probe.txt"
        page.write_text('<p id="probe">PROBE_OK</p>\n<p>Local document only. This is not the board component.</p>\n',
                        encoding="utf-8")
        message = self.refused(state, "prepare", dict(done, harness_runs=[dict(run, evidence=str(page))]))
        self.assertIn("shows no test run ShipLoop can read", message)
        self.assertIn("board component [unit]", message)
        none = self.repo / "none.txt"
        none.write_text("No tests found, exiting with code 1\n", encoding="utf-8")
        self.assertIn("ran no test", self.refused(state, "prepare", dict(done, harness_runs=[dict(run, evidence=str(none))])))
        # The named exit: the runner's own summary of one test it ran (run 5b's evidence, colours and all).
        ran = self.repo / "ran.txt"
        ran.write_text("\x1b[1mTests:       \x1b[22m\x1b[1m\x1b[32m1 passed\x1b[39m\x1b[22m, 1 total\nEXIT:0\n",
                       encoding="utf-8")
        navigator._check_submitted_layers(state, "prepare", dict(done, harness_runs=[dict(run, evidence=str(ran))]))

    def test_prepare_shows_each_prerequisite_harness_running(self) -> None:
        state = self.strategy_state([dict(self.UNIT, status="prerequisite")], stage="prepare")
        done = {"outcome": "done", "summary": "s"}
        self.assertIn("lists harness_runs", self.refused(state, "prepare", done))
        self.assertIn("no run for the prerequisite rows board component [unit]",
                      self.refused(state, "prepare", dict(done, harness_runs=[])))
        run = {"code": "board component", "layer": "unit", "command": "npm run test:unit -- board",
               "evidence": str(self.repo / "missing.txt")}
        self.assertIn("is not an existing absolute file", self.refused(state, "prepare", dict(done, harness_runs=[run])))
        output = self.repo / "harness-run.txt"
        output.write_text("Tests:       1 passed, 1 total\n", encoding="utf-8")
        navigator._check_submitted_layers(state, "prepare", dict(done, harness_runs=[dict(run, evidence=str(output))]))
        # The template names each prerequisite row, so only the command and its output are left to fill.
        template = navigator._result_template(state, "prepare")
        self.assertIn('"code": "board component"', template)
        self.assertIn(layers.HARNESS_RUN_TEMPLATE["command"], template)
        # No prerequisite row: no field asked for.
        navigator._check_submitted_layers(self.strategy_state([self.UNIT], stage="prepare"), "prepare", done)

    def test_prepare_e2e_prerequisite_requires_a_saved_readable_one_test_run(self) -> None:
        e2e = dict(self.E2E, status="prerequisite", reason="the discovered host route needs setup")
        state = self.strategy_state([e2e], stage="prepare")
        done = {"outcome": "done", "summary": "s"}
        run = {"code": "board component", "layer": "e2e", "command": "python3 test/stand-in-browser.test.py"}

        self.assertIn("lists harness_runs", self.refused(state, "prepare", done))
        self.assertIn("no run for the prerequisite rows board component [e2e]",
                      self.refused(state, "prepare", dict(done, harness_runs=[])))

        title_only = self.repo / "stand-in-title.txt"
        title_only.write_text("Stand-in page title: Browser route is alive\n", encoding="utf-8")
        message = self.refused(state, "prepare", dict(done, harness_runs=[dict(run, evidence=str(title_only))]))
        self.assertIn("shows no test run ShipLoop can read", message)

        ran = self.repo / "e2e-one-test.txt"
        ran.write_text("Tests: 1 passed, 1 total\n", encoding="utf-8")
        navigator._check_submitted_layers(state, "prepare", dict(done, harness_runs=[dict(run, evidence=str(ran))]))

    def test_external_target_access_can_remain_unverified_for_e2e(self) -> None:
        state = self.strategy_state([self.UNIT, self.E2E])
        navigator._check_submitted_layers(state, "test-strategy",
                                          {"outcome": "done", "summary": "s", "test_layers": [self.UNIT, self.E2E],
                                           "targets": []})

    def test_an_inspected_criterion_names_code_and_a_layer_with_no_runner(self) -> None:
        state = self.strategy_state([self.UNIT, self.E2E])
        command = {"command": "npm test -- -t TC-1", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]}
        plan = {"outcome": "done", "summary": "s", "criteria": [{"id": "C1", "text": "x"}], "test_commands": [command]}
        self.assertIn("confirm", self.refused(state, "step-plan", plan))
        inspected = {"id": "C1", "text": "x", "confirm": "inspected", "code": "board component"}
        message = self.refused(state, "step-plan", dict(plan, criteria=[inspected]))
        self.assertIn("name no test_layers row (code and layer) whose status is unverified (board component [e2e])",
                      message)
        self.assertIn("set confirm executed", message)
        self.assertIn("are inspected", self.refused(state, "step-plan",
                                                    dict(plan, criteria=[dict(inspected, layer="unit")])))
        navigator._check_submitted_layers(state, "step-plan", dict(plan, criteria=[dict(inspected, layer="e2e")]))
        navigator._check_submitted_layers(state, "step-plan", dict(plan, criteria=[dict(inspected, confirm="executed")]))

    def test_an_executed_criterion_needs_a_command_that_runs_more_than_a_text_search(self) -> None:
        state = self.strategy_state([self.UNIT])
        grep = {"command": "grep -q 'class Board' src/board.js", "suite": "check", "criteria": ["C1"]}
        plan = {"outcome": "done", "summary": "s", "criteria": [{"id": "C1", "text": "x", "confirm": "executed"}],
                "test_commands": [grep]}
        message = self.refused(state, "step-plan", plan)
        self.assertIn("criteria C1 are executed, but every command naming them only searches text", message)
        self.assertIn("confirm searched", message)
        # The named exits: a command that runs the code, or searched for text the item writes.
        runs = {"command": "node --test test/board.test.js", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]}
        navigator._check_submitted_layers(state, "step-plan", dict(plan, test_commands=[grep, runs]))
        navigator._check_submitted_layers(state, "step-plan", dict(
            plan, criteria=[{"id": "C1", "text": "x", "confirm": "searched"}]))
        for command, only in (("grep -q x a.js", True), ("cd src && rg -q x", True), ("! grep -q TypeError log", True),
                              ("node cli.js | grep -q ok", False), ("FOO=1 npm test", False), ("true", False),
                              # quoted text is one word (the step-boundary replay, Astra's finding on p0's search)
                              (P0_SEARCH, True), ("grep -q 'a|b' f && node t.js", False),
                              ("rg -q x\nrg -q y", True), ('grep -q "unclosed f', False)):
            with self.subTest(command=command):
                self.assertEqual(layers.search_only(command), only)

    def test_the_historical_p0_search_recorded_as_focused_is_refused(self) -> None:
        # The exact command whose late send-back motivated the refusal (2026-10-30 run, step plan
        # nav-49a22f541c1b4ca4af8b7e062965166d): its quoted docstrings hold semicolons, which the first classifier split as
        # commands, so 1.34.0 let it through (Astra's review of the step-boundary replay, 2026-11-13).
        state = self.strategy_state([self.UNIT])
        plan = {"outcome": "done", "summary": "s", "criteria": [{"id": "C3", "text": "x", "confirm": "searched"}],
                "test_commands": [{"command": P0_SEARCH, "suite": "focused", "criteria": ["C3"]}]}
        self.assertIn("is recorded suite focused but only searches text", self.refused(state, "step-plan", plan))

    def test_a_search_recorded_as_a_focused_command_is_refused_and_a_check_passes(self) -> None:
        # A focused command prints test IDs and counts for the test stage; a search prints neither, so it can only fail
        # there (p0-terra's late send-back and its 16 minutes of replayed steps; csv-report s2 in step-plan round 2).
        state = self.strategy_state([self.UNIT])
        search = {"command": "rg -F -n 'Parse a string into records' src/records.js", "suite": "focused",
                  "ids": ["TC-3"], "criteria": ["C3"]}
        plan = {"outcome": "done", "summary": "s", "criteria": [{"id": "C3", "text": "x", "confirm": "searched"}],
                "test_commands": [search]}
        message = self.refused(state, "step-plan", plan)
        self.assertIn("is recorded suite focused but only searches text", message)
        self.assertIn("Record it with suite check and no ids or min_tests", message)
        check = {"command": search["command"], "suite": "check", "criteria": ["C3"]}
        navigator._check_submitted_layers(state, "step-plan", dict(plan, test_commands=[check]))
        runs = dict(search, command="node --test test/records.test.js && rg -q 'Parse' src/records.js")
        navigator._check_submitted_layers(state, "step-plan", dict(
            plan, criteria=[{"id": "C3", "text": "x", "confirm": "executed"}], test_commands=[runs]))

    def test_a_step_plan_with_code_lists_its_own_rows_when_the_run_recorded_none(self) -> None:
        state = self.strategy_state(None, test_layers_na="The run planned documents only.")
        command = {"command": "node --test", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]}
        plan = {"outcome": "done", "summary": "s", "paths": ["src/board.js"], "test_commands": [command],
                "criteria": [{"id": "C1", "text": "x", "confirm": "executed"}]}
        message = self.refused(state, "step-plan", plan)
        self.assertIn("this item's paths hold code (src/board.js)", message)
        navigator._check_submitted_layers(state, "step-plan", dict(plan, test_layers=[self.UNIT]))
        navigator._check_submitted_layers(state, "step-plan", dict(plan, paths=["docs/board.md"]))
        # The item's rows join the run's in the later packets' Test layers block.
        row = {"action": "sp1", "stage": "step-plan", "workitem": "W1", "outcome": "done"}
        later = item_state(self.repo, "W1", [({"action": "ts1", "stage": "test-strategy", "workitem": None,
                                               "outcome": "done"},
                                              {"outcome": "done", "summary": "s", "test_layers_na": "docs", "targets": []}),
                                             (row, dict(plan, test_layers=[self.UNIT]))], "test-spec")
        self.assertEqual(navigator._test_layers(later, "W1")[0], [self.UNIT])

    def test_a_command_names_a_targets_row_or_none_and_the_template_asks_only_when_a_target_keeps_state(self) -> None:
        org = {"target": "the shared org", "keeps_state": "yes", "base_state_route": "a destructive deploy first"}
        state = self.strategy_state([self.UNIT], targets=[org])
        focused = {"command": "npm test -- -t TC-1", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]}
        plan = {"outcome": "done", "summary": "s", "criteria": [{"id": "C1", "text": "x", "confirm": "executed"}],
                "test_commands": [focused]}
        self.assertIn("names target `the org`, which is no test-strategy targets row (the shared org)",
                      self.refused(state, "step-plan", dict(plan, test_commands=[dict(focused, target="the org")])))
        # The named exits: name the row, or leave target out for a command on the checkout (Sol pass 2, finding 4:
        # a rule that every command name a target made the second exit refuse itself).
        navigator._check_submitted_layers(state, "step-plan", dict(plan, test_commands=[dict(focused, target="the shared org")]))
        navigator._check_submitted_layers(state, "step-plan", plan)
        plain = self.strategy_state([self.UNIT])
        self.assertIn(navigator.TARGET_PLACEHOLDER, navigator._result_template(state, "step-plan"))
        self.assertNotIn(navigator.TARGET_PLACEHOLDER, navigator._result_template(plain, "step-plan"))

    def test_the_packets_print_the_layers_grouped_with_each_reason_a_reader_needs(self) -> None:
        lines = layers.packet_lines([self.UNIT, dict(self.UNIT, code="rules"), self.E2E],
                                    [{"target": "the shared org", "keeps_state": "yes",
                                      "base_state_route": "a destructive deploy first"},
                                     {"target": "the checkout", "keeps_state": "no", "base_state_route": "n/a"}])
        self.assertIn("- unit · the component test runner · available: board component, rules", lines)
        self.assertIn("- e2e · Chrome DevTools against the hosted target · unverified "
                      "(the required target account is not authorized for this run): board component", lines)
        self.assertIn("- the shared org: keeps state yes; base state: a destructive deploy first", lines)
        self.assertIn("- the checkout: keeps state no", lines)
        self.assertEqual(layers.criterion_label({"id": "C2", "confirm": "inspected", "code": "board component",
                                                 "layer": "e2e"}), "C2 [inspected: board component e2e]")
        self.assertEqual(layers.criterion_label({"id": "C1", "confirm": "executed"}), "C1 [executed]")


class PrimaryGateTests(RepoCase):
    """Run-5 batch F6: a live run (2026-10-24) accepted the request's main outcome for a person on source words and
    deferred assumptions.  The spec lists the primary requirements in `primary`; every unverified row names its
    `requirement` and `lower_layer_check`; a primary requirement's row is accepted only with the ID of a test ShipLoop's
    own test records show passing in a case for that requirement, else add-work adds that test."""

    UNIT = {"outcome": "a person plays a full game in the browser", "requirement": "R-1",
            "reason": "no browser reaches the hosted page from this host", "lower_layer_check": "TC-1",
            "settle": "play one game and report the result", "owner": "the user", "due_stage": "handoff"}

    def setUp(self) -> None:
        super().setUp()
        self.home("spec.md", "## Requirements\n\n- R-1: Play a game.\n- R-2: Keep a score.\n\n## Retired\n\n"
                             "- R-4: Dropped.\n")

    def refused(self, call) -> str:
        with self.assertRaises(primary.PrimaryError) as caught:
            call()
        return str(caught.exception)

    def run_state(self, *, cases: list, record: dict | None, primary_ids: list | None = None,
                  record_item: str | None = "W1") -> dict:
        """A run at product-acceptance: the spec (its primary list), W1's test-spec cases and W1's accepted test action,
        whose ShipLoop record ``record`` is written under the run folder (none when it is None)."""
        spec = {"outcome": "done", "summary": "s"}
        if primary_ids is not None:
            spec["primary"] = primary_ids
        rows = [({"action": "sp0", "stage": "spec", "workitem": None, "outcome": "done"}, spec),
                ({"action": "ts1", "stage": "test-spec", "workitem": "W1", "outcome": "done"},
                 {"outcome": "done", "summary": "s", "test_cases": cases}),
                ({"action": "t1", "stage": "test" if record_item else "system-test", "workitem": record_item,
                  "outcome": "done"}, {"outcome": "done", "summary": "s"})]
        state = item_state(self.repo, "W1", rows, "test")
        state.update(status="active", stage="product-acceptance")
        if record is not None:
            store.atomic_write_text(self.root / "tests" / "t1-verify1.md",
                                    store.dumps(record, "ShipLoop test-loop verification"))
        return state

    @staticmethod
    def record(*, passed: bool = True, status: str = "passed", ids: tuple = ("TC-1", "TC-2")) -> dict:
        return {"schema": "shiploop-test-loop/v2", "action": "t1", "stage": "test", "work_item": "W1",
                "passed": passed, "disposition": "passed" if passed else "failed",
                "runs": [{"command": "npm test", "suite": "focused", "ids": list(ids), "status": status,
                          "ids_missing": []}]}

    CASES = [dict(CASE, id="TC-1", requirement="R-1"), dict(CASE, id="TC-2", requirement="R-2")]

    def check(self, state: dict, rows: list) -> None:
        primary.check_unverified(self.root, state, "product-acceptance",
                                 {"outcome": "done", "summary": "s", "unverified": rows})

    def test_a_done_spec_lists_primary_requirements_that_have_current_entries(self) -> None:
        done = {"outcome": "done", "summary": "s"}
        for result, fragment in ((done, "a done spec result lists primary"),
                                 (dict(done, primary=[]), "primary lists at least one R-<n>"),
                                 (dict(done, primary=[primary.PLACEHOLDER]), "still holds the template placeholder"),
                                 (dict(done, primary=["R-1", "AD-1"]), "primary names AD-1: list requirement IDs only"),
                                 (dict(done, primary=["R-1", "R-1"]), "primary lists an ID twice"),
                                 (dict(done, primary=["R-1", "R-3", "R-4"]), "primary names R-3, R-4, with no current "
                                                                            "entry in " + str(self.repo / knowledge.HOME
                                                                                              / "spec.md"))):
            with self.subTest(fragment):
                self.assertIn(fragment, self.refused(lambda: primary.check_spec(self.repo, "spec", result)))
        primary.check_spec(self.repo, "spec", dict(done, primary=["R-1", "R-2"]))
        primary.check_spec(self.repo, "spec", {"outcome": "blocked", "summary": "s"})   # only a done spec
        primary.check_spec(self.repo, "plan", done)                                       # only the spec stage
        # The field belongs to a done spec result; the template states its bar.
        with self.assertRaisesRegex(navigator.NavigatorError, "primary is allowed only on a done spec result"):
            canonical(dict(done, primary=["R-1"]), "plan")
        self.assertEqual(canonical(dict(done, primary=[" R-1 "]), "spec")["primary"], ["R-1"])
        self.assertIn(primary.PLACEHOLDER, navigator._result_template({}, "spec"))

    def test_a_primary_outcome_needs_a_test_shiploop_saw_pass_in_a_case_for_its_requirement(self) -> None:
        state = self.run_state(cases=self.CASES, record=self.record(), primary_ids=["R-1"])
        self.check(state, [self.UNIT])
        for label, row, fragment in (
                ("a test of another requirement", dict(self.UNIT, lower_layer_check="TC-2"), "(passed: TC-1)"),
                ("a reason", dict(self.UNIT, lower_layer_check="no browser here"), "(passed: TC-1)")):
            with self.subTest(label):
                message = self.refused(lambda: self.check(state, [row]))
                self.assertIn("unverified[0] is an outcome of R-1, a primary requirement (spec primary)", message)
                self.assertIn(fragment, message)
                self.assertIn("report add-work with one corrective work item that adds it: "
                              + stage_spec.ADD_WORK_SHAPE, message)
        # Not passing in ShipLoop's records: a refused record, a failed run, an outer stage's record, no record.
        for label, built in (("a record that did not pass", dict(record=self.record(passed=False))),
                             ("a run that failed", dict(record=self.record(status="failed"))),
                             ("a system-test record", dict(record=self.record(), record_item=None)),
                             ("no record", dict(record=None))):
            with self.subTest(label):
                (self.root / "tests" / "t1-verify1.md").unlink(missing_ok=True)
                found = self.run_state(cases=self.CASES, primary_ids=["R-1"], **built)
                self.assertIn("(none has passed)", self.refused(lambda: self.check(found, [self.UNIT])))

    def test_a_requirement_that_is_not_primary_takes_a_reason_and_every_requirement_needs_its_entry(self) -> None:
        state = self.run_state(cases=self.CASES, record=None, primary_ids=["R-2"])
        self.check(state, [dict(self.UNIT, lower_layer_check="no unit test can drive a browser; the rules are tested")])
        for ident in ("R-3", "R-4"):   # no entry, and a retired one
            with self.subTest(ident):
                self.assertIn("unverified[0].requirement " + ident + " has no current entry in",
                              self.refused(lambda: self.check(state, [dict(self.UNIT, requirement=ident)])))
        # A spec result without primary (unmeasured): no row needs a passed test.
        self.check(self.run_state(cases=self.CASES, record=None), [dict(self.UNIT, lower_layer_check="a reason")])
        # NFR-<n> entries under ## Non-functional requirements are also valid targets in unverified/settled.
        self.home("spec.md", "## Requirements\n\n- R-1: One.\n- R-2: Two.\n\n## Non-functional requirements\n\n"
                             "- NFR-1: Light theme first.\n\n## Retired\n\n- R-4: Old.\n- NFR-2: Old NFR.\n")
        self.check(self.run_state(cases=self.CASES, record=None),
                   [dict(self.UNIT, requirement="NFR-1", lower_layer_check="theme visual check deferred")])
        for ident in ("NFR-9", "NFR-2"):
            with self.subTest(nfr=ident):
                self.assertIn("unverified[0].requirement " + ident + " has no current entry in",
                              self.refused(lambda: self.check(self.run_state(cases=self.CASES, record=None),
                                                              [dict(self.UNIT, requirement=ident)])))
        # The shape: one R-<n> or NFR-<n> per row, checked with the other fields at the CLI gate.
        with self.assertRaisesRegex(unverified.UnverifiedError, "is not one requirement ID"):
            unverified.check_submitted("product-acceptance", {"outcome": "done", "unverified": [
                dict(self.UNIT, requirement="R-1, R-2")]})

    def test_product_acceptance_prints_the_primary_requirements_with_the_tests_that_passed_for_each(self) -> None:
        state = self.run_state(cases=self.CASES, record=self.record(), primary_ids=["R-1", "R-2"])
        lines = primary.packet_lines(self.root, state, "product-acceptance")
        self.assertTrue(lines[0].startswith("Primary requirements (spec primary): an unverified row for one is accepted "
                                            "only when its lower_layer_check is a test ID below"), lines)
        self.assertEqual(lines[1:], ["- R-1: TC-1", "- R-2: TC-2"])
        (self.root / "tests" / "t1-verify1.md").unlink()
        none = self.run_state(cases=self.CASES, record=None, primary_ids=["R-1"])
        self.assertEqual(primary.packet_lines(self.root, none, "product-acceptance")[1:], ["- R-1: none passed"])
        self.assertIn("records none", primary.packet_lines(self.root, self.run_state(cases=[], record=None),
                                                           "product-acceptance")[0])
        self.assertEqual(primary.packet_lines(self.root, state, "handoff"), [])


class PlanCoverageTests(RepoCase):
    """F3 of docs/shiploop-planning-speed-and-caps-plan-2026-10-28.md (owner, 2026-10-28): coverage of the primary
    requirements is a property of the plan, not of the last test-spec.  Each work item names in ``follows`` the R-<n> it
    serves (and the AD-<n> it follows); a done plan, and a done reflect-and-revise that replaces the future queue, leave every
    primary requirement in some work item's follows, each ID there with an entry in the living files.  TS1, which asked
    the last test-spec for a case or a suite row per primary requirement, is gone."""

    def setUp(self) -> None:
        super().setUp()
        self.home("spec.md", "## Requirements\n\n- R-1: Play a game.\n- R-2: Keep a score.\n\n## Retired\n\n"
                             "- R-4: Dropped.\n")
        self.home("architecture.md", "## Decisions\n\n### AD-1 Plain modules\n\nWhy.\n")

    def refused(self, call) -> str:
        with self.assertRaises(primary.PrimaryError) as caught:
            call()
        return str(caught.exception)

    def state_at(self, stage: str, *, primary_ids: list | None = None, work_items: list | None = None,
                 work_index: int = 0) -> dict:
        """The run at ``stage`` with the spec's ``primary`` (none recorded when None) and the queue ``work_items``."""
        spec = {"outcome": "done", "summary": "s"}
        if primary_ids is not None:
            spec["primary"] = primary_ids
        state = item_state(self.repo, "W1", [({"action": "sp0", "stage": "spec", "workitem": None, "outcome": "done"},
                                              spec)], stage)
        state.update(stage=stage, work_items=work_items or [{"id": "W1", "title": "one"}], work_index=work_index)
        return state

    @staticmethod
    def done(work_items: list | None = None) -> dict:
        result = {"outcome": "done", "summary": "s"}
        if work_items is not None:
            result["work_items"] = work_items
        return result

    def test_a_plan_that_leaves_a_primary_requirement_out_of_every_follows_is_refused_naming_it(self) -> None:
        state = self.state_at("plan", primary_ids=["R-1", "R-2"])
        one = {"id": "W1", "title": "one", "follows": ["R-1"]}
        message = self.refused(lambda: primary.check_queue(state, "plan", self.done([one, {"id": "W2", "title": "two"}])))
        self.assertIn("every primary requirement (spec primary) is served by a work item whose follows names it", message)
        self.assertIn("no work item of this plan names R-2.", message)
        self.assertIn("Widen the work item that serves it", message)
        self.assertIn('"follows": ["R-2"]', message)
        # The retained queue (a plan that gives no work_items) is held to the same rule.
        self.assertIn("names R-1, R-2.", self.refused(lambda: primary.check_queue(state, "plan", self.done())))
        # The two exits the refusal names: widen the item that serves it, or add one.
        primary.check_queue(state, "plan", self.done([dict(one, follows=["R-1", "R-2"])]))
        primary.check_queue(state, "plan", self.done([one, {"id": "W2", "title": "two", "follows": ["R-2", "AD-1"]}]))

    def test_each_follows_id_a_queue_gives_needs_an_entry_in_the_living_files(self) -> None:
        state = self.state_at("plan", primary_ids=["R-1"])
        message = self.refused(lambda: primary.check_queue(state, "plan", self.done(
            [{"id": "W1", "title": "one", "follows": ["R-1", "R-9", "AD-2"]}])))
        self.assertTrue(message.startswith("work_items follows names R-9, AD-2, with no entry"), message)
        self.assertIn(str(self.repo / knowledge.HOME / "spec.md") + " (R-)", message)
        self.assertIn(str(self.repo / knowledge.HOME / "architecture.md") + " (AD-)", message)
        # plan may add an AD-<n> under ## Decisions before it cites it; reflect-and-revise may add no requirement (a missing one
        # is a scope change), so its refusal names no entry to write.
        self.assertTrue(message.endswith(": cite only IDs with an entry, or write the entry first"), message)
        later = self.state_at("reflect-and-revise", primary_ids=["R-1"],
                              work_items=[{"id": "W1", "title": "one", "follows": ["R-1"]}])
        message = self.refused(lambda: primary.check_queue(later, "reflect-and-revise", self.done(
            [{"id": "W2", "title": "two", "follows": ["R-9"]}])))
        self.assertTrue(message.startswith("work_items follows names R-9, with no entry"), message)
        self.assertTrue(message.endswith(": cite only IDs with an entry"), message)
        # A retired requirement still has an entry, as in a step plan's follows; the spec's primary list is checked
        # for current entries at the spec stage.
        primary.check_queue(state, "plan", self.done([{"id": "W1", "title": "one", "follows": ["R-1", "R-4", "AD-1"]}]))

    def test_a_reflect_and_revise_that_replaces_the_queue_keeps_each_primary_requirement_followed(self) -> None:
        queue = [{"id": "W1", "title": "one", "follows": ["R-1"]}, {"id": "W2", "title": "two", "follows": ["R-2"]}]
        state = self.state_at("reflect-and-revise", primary_ids=["R-1", "R-2"], work_items=queue, work_index=0)
        message = self.refused(lambda: primary.check_queue(state, "reflect-and-revise", self.done(
            [{"id": "W3", "title": "three"}])))
        self.assertIn("no work item of the queue this result leaves (the completed and current items, then the "
                      "work_items given) names R-2.", message)
        primary.check_queue(state, "reflect-and-revise", self.done([{"id": "W3", "title": "three", "follows": ["R-2"]}]))
        primary.check_queue(state, "reflect-and-revise", self.done())       # no work_items: the queue stays as it was
        # The completed and current items count: W1 already serves both.
        both = [dict(queue[0], follows=["R-1", "R-2"]), queue[1]]
        primary.check_queue(self.state_at("reflect-and-revise", primary_ids=["R-1", "R-2"], work_items=both),
                            "reflect-and-revise", self.done([]))

    def test_no_primary_list_another_stage_or_another_outcome_is_not_asked(self) -> None:
        bare = [{"id": "W1", "title": "one"}]
        primary.check_queue(self.state_at("plan"), "plan", self.done(bare))               # the spec recorded none
        for stage in ("step-plan", "test-spec", "verify"):
            primary.check_queue(self.state_at(stage, primary_ids=["R-1"]), stage, self.done(bare))
        primary.check_queue(self.state_at("plan", primary_ids=["R-1"]), "plan",
                            {"outcome": "blocked", "summary": "s", "work_items": bare})

    def test_the_plan_and_reflect_and_revise_packets_name_the_work_items_following_each(self) -> None:
        state = self.state_at("plan", primary_ids=["R-1", "R-2"])
        # The plan head has the least room, so the plan gets one short line, and no item exists yet to follow anything.
        self.assertEqual(primary.packet_lines(self.root, state, "plan"),
                         ["Primary requirements (spec primary), each in a work item's follows: R-1 R-2."])
        queue = [{"id": "W1", "title": "one", "follows": ["R-1"]}, {"id": "W2", "title": "two", "follows": ["R-1", "R-2"]}]
        later = self.state_at("reflect-and-revise", primary_ids=["R-1", "R-2"], work_items=queue)
        self.assertEqual(primary.packet_lines(self.root, later, "reflect-and-revise"),
                         ["Primary requirements (spec primary) and the work items following each now: R-1 W1, W2; R-2 W2. "
                          "The queue you leave keeps each in some work item's follows."])
        many = self.state_at("plan", primary_ids=["R-" + str(n) for n in range(1, 10)])
        shown = primary.packet_lines(self.root, many, "plan")
        self.assertEqual(len(shown), 1)
        self.assertIn("R-6; +3 more (spec primary).", shown[0])
        self.assertNotIn("R-7", shown[0])
        self.assertEqual(primary.packet_lines(self.root, self.state_at("plan"), "plan"), [])     # none recorded
        self.assertEqual(primary.packet_lines(self.root, later, "test-spec"), [])                # no longer asked

    def test_a_work_items_follows_is_a_list_of_entry_ids_each_once_and_reloads_unchanged(self) -> None:
        row = {"id": "W1", "title": "one", "follows": ["R-1", "AD-2"], "context": "c"}
        done = canonical({"outcome": "done", "summary": "s", "work_items": [row]}, "plan")
        self.assertEqual(done["work_items"], [row])
        self.assertEqual(canonical(done, "plan"), done)                    # a saved state reloads unchanged
        for bad in ("R-1", ["R1"], ["R-1", "R-1"], [3], ["<R-<n> or AD-<n> this item follows>"]):
            with self.subTest(bad=bad), self.assertRaises(navigator.NavigatorError) as caught:
                canonical({"outcome": "done", "summary": "s", "work_items": [dict(row, follows=bad)]}, "plan")
            self.assertIn("work item W1's follows is a list of the R-<n> it serves and the AD-<n> it follows",
                          str(caught.exception))
        # The test-spec field TS1 read is gone (one supported version): a result that still holds it is refused.
        with self.assertRaisesRegex(navigator.NavigatorError, "result has unsupported fields: suite_requirements"):
            canonical({"outcome": "done", "summary": "s",
                       "suite_requirements": [{"requirement": "R-1", "command": "npm test"}]}, "test-spec")


class HandoffGateTests(GateCase):
    def test_step_plan_needs_follows_whose_ids_have_entries_in_the_living_files(self) -> None:
        state = item_state(self.repo, "W1", [], "step-plan")
        done = {"outcome": "done", "summary": "s"}
        message = self.refusal(state, "step-plan", done)
        self.assertTrue(message.startswith("Add follows to "), message)
        self.assertIn('"follows": ["R-3", "AD-2"]', message.splitlines()[1])
        self.accepts(state, "step-plan", dict(done, follows=[]))
        self.accepts(state, "step-plan", dict(done, follows=["R-1", "R-2", "AD-1", "R-4"]))   # retired still has an entry
        message = self.refusal(state, "step-plan", dict(done, follows=["R-1", "R-9", "AD-2"]))
        self.assertTrue(message.startswith("Fix the follows IDs in "), message)
        self.assertIn(str(self.repo / knowledge.HOME / "spec.md"), message.splitlines()[1])
        self.assertIn(str(self.repo / knowledge.HOME / knowledge.ARCHITECTURE), message.splitlines()[1])
        self.assertIn("does not add new R- entries", message.splitlines()[1])
        self.assertIn("add its entry to " + str(self.repo / knowledge.HOME / knowledge.ARCHITECTURE),
                      message.splitlines()[1])
        self.assertEqual(message.splitlines()[-1], "No entry: R-9, AD-2.")

    def test_a_wrong_type_is_a_refusal_with_its_route_not_a_crash(self) -> None:
        state = item_state(self.repo, "W1", [], "step-plan")
        message = self.refusal(state, "step-plan", {"outcome": "done", "summary": "s", "follows": "R-1"})
        self.assertIn("follows", message.splitlines()[0])

    def test_test_cases_match_this_items_focused_ids_both_ways_with_real_criteria_and_requirements(self) -> None:
        state = two_items(self.repo)
        done = {"outcome": "done", "summary": "s", "assumptions": []}
        case = dict(CASE, id="TC-3", criterion="C3")
        self.accepts(state, "test-spec", dict(done, test_cases=[case]))
        message = self.refusal(state, "test-spec", done)
        self.assertTrue(message.startswith("Add test_cases to "), message)
        self.assertEqual(message.splitlines()[-1], "Focused IDs: TC-3.")
        message = self.refusal(state, "test-spec", dict(done, test_cases=[case, dict(CASE, id="TC-1", criterion="C3")]))
        self.assertTrue(message.startswith("Fix the case IDs in "), message)        # W1's ID no longer counts
        self.assertIn("report send-back", message)
        self.assertEqual(message.splitlines()[-1], "Not listed by a focused command of W2: TC-1.")
        message = self.refusal(state, "test-spec", dict(done, test_cases=[]))
        self.assertTrue(message.startswith("Add test_cases to "), message)
        first = item_state(self.repo, "W1", [plan_row("sp1", "W1", ["TC-1", "TC-2"], ["C1", "C2"])], "test-spec")
        message = self.refusal(first, "test-spec", dict(done, test_cases=[dict(CASE, criterion="C2")]))
        self.assertTrue(message.startswith("Add the missing cases to "), message)
        self.assertEqual(message.splitlines()[-1], "Focused IDs with no case: TC-2.")
        message = self.refusal(state, "test-spec", dict(done, test_cases=[dict(case, criterion="C9")]))
        self.assertTrue(message.startswith("Fix the case criteria in "), message)
        self.assertEqual(message.splitlines()[-1], "TC-3 names C9; the criteria are C3.")
        message = self.refusal(state, "test-spec", dict(done, test_cases=[dict(case, requirement="R-1 and R-12")]))
        self.assertTrue(message.startswith("Fix case requirements in "), message)
        self.assertEqual(message.splitlines()[-1], "TC-3 names R-12.")
        message = self.refusal(state, "test-spec", dict(done, test_cases=[dict(case, requirement="R-4")]))
        self.assertTrue(message.startswith("Fix case requirements in "), message)
        self.assertIn("active (non-retired) R-<n>", message)
        self.assertEqual(message.splitlines()[-1], "TC-3 names retired R-4.")

    def test_an_item_with_no_focused_ids_needs_no_cases(self) -> None:
        state = item_state(self.repo, "W1", [plan_row("sp1", "W1", [], [])], "test-spec")
        self.accepts(state, "test-spec", {"outcome": "done", "summary": "s", "assumptions": []})
        self.accepts(state, "test-spec", {"outcome": "done", "summary": "s", "assumptions": [], "test_cases": []})

    def test_release_verify_needs_lessons_and_no_placeholder_is_accepted(self) -> None:
        state = item_state(self.repo, "W1", [], "release-verify")
        done = {"outcome": "done", "summary": "s", "assumptions": []}
        self.assertTrue(self.refusal(state, "release-verify", done).startswith("Add lessons to "))
        self.accepts(state, "release-verify", dict(done, lessons=LESSONS))
        template = navigator.HANDOFF_PLACEHOLDERS
        placeholder = dict(LESSONS, considerations=next(v for v in template if "risk" in v))
        message = self.refusal(state, "release-verify", dict(done, lessons=placeholder))
        self.assertTrue(message.startswith("Replace placeholders in "), message)
        self.assertEqual(message.splitlines()[-1], "Still a template placeholder: lessons.considerations.")

    def test_every_template_placeholder_is_refused(self) -> None:
        # "stage" is outside the inner loop (build plan S2.2's concerns preview needs it once "accepted" is present):
        # _current_work_item short-circuits on it without touching work_items/work_index.
        bare = {"repo": str(self.repo), "work_items": [], "history": [], "accepted": {}, "stage": "plan"}
        # A case's optional mock (design T F5) is printed by the case refusal's shape, not the template.
        shapes = str(navigator.HANDOFF_SHAPES) + expectations._TEST_CASE_SHAPE
        for value in navigator.HANDOFF_PLACEHOLDERS:
            self.assertTrue(value == "R-<n>" or value.startswith("<") and value.endswith(">"), value)
            self.assertIn(value, shapes)                       # every placeholder is one a printed shape carries
        self.assertIn(navigator.FOLLOWS_PLACEHOLDER, navigator._result_template(bare, "step-plan"))
        self.assertIn('"open_next": "<what a later run should pick up, or none>"',
                      navigator._result_template(bare, "release-verify"))
        # The aggressive re-cut (2026-10-11) puts each required hand-off key in the template itself; the fill line says a
        # blocked or other outcome drops them. implement's optional not_covered stays out.
        for stage in ("test-spec", "implement", "document", "reflect-and-revise"):
            printed = navigator._result_template(bare, stage)
            for key in ("test_cases", "not_covered", "assumptions", "lessons", "follows"):
                self.assertEqual('"' + key + '"' in printed, key in navigator._required_handoff_keys(stage),
                                 (stage, key))
        state = two_items(self.repo)
        oracle = next(v for v in navigator.HANDOFF_PLACEHOLDERS if "observes" in v)
        message = self.refusal(state, "test-spec", {"outcome": "done", "summary": "s", "assumptions": [],
                                                    "test_cases": [dict(CASE, id="TC-3", criterion="C3", oracle=oracle)]})
        self.assertEqual(message.splitlines()[-1], "Still a template placeholder: test_cases[0].oracle.")

    def test_open_items_at_the_new_stages_name_a_later_outer_stage_or_the_items_reflect_and_revise(self) -> None:
        row = {"id": "A1", "assumption": "The tab renders.", "disposition": "open", "settle": "open it",
               "reason": "no browser", "due_stage": "release-verify"}
        done = {"outcome": "done", "summary": "s"}
        cases = {"test-spec": dict(done, test_cases=[dict(CASE, id="TC-3", criterion="C3")]),
                 "document": dict(done, knowledge=KNOWLEDGE)}
        for stage in sorted(assumptions.STAGES - {"plan"}):
            with self.subTest(stage):
                state = two_items(self.repo, stage)
                result = dict(cases.get(stage, done), lessons=LESSONS) if stage == "release-verify" else cases.get(stage, done)
                if stage in assumptions.OPTIONAL_OPEN_ITEM_STAGES:
                    self.accepts(state, stage, result)
                else:
                    message = self.refusal(state, stage, result)
                    self.assertTrue(message.startswith("Add assumptions to "), message)
                allowed = list(assumptions.allowed_due_stages(stage))
                for due_stage in allowed:
                    self.accepts(state, stage, dict(result, assumptions=[dict(row, due_stage=due_stage)]))
                for due_stage in ("W1", stage, "reflect-and-revise", "intake"):
                    if due_stage in allowed:
                        continue
                    message = self.refusal(state, stage, dict(result, assumptions=[dict(row, due_stage=due_stage)]))
                    self.assertTrue(message.startswith("Fix the due stages in "), message)
                    self.assertIn("A1 names '" + due_stage + "'; the allowed due stages are " + ", ".join(allowed) + ".", message)

    def test_every_refusal_line_one_is_the_fix_the_result_path_and_the_next_step_on_each_route(self) -> None:
        state = two_items(self.repo)
        faults = [
            ("step-plan", item_state(self.repo, "W1", [], "step-plan"), {"outcome": "done", "summary": "s"}),
            ("step-plan", item_state(self.repo, "W1", [], "step-plan"),
             {"outcome": "done", "summary": "s", "follows": ["R-77"]}),
            ("test-spec", state, {"outcome": "done", "summary": "s", "assumptions": []}),
            ("test-spec", state, {"outcome": "done", "summary": "s", "assumptions": [],
                                  "test_cases": [dict(CASE, id="TC-9", criterion="C3")]}),
            ("test-spec", state, {"outcome": "done", "summary": "s", "assumptions": [],
                                  "test_cases": [dict(CASE, id="TC-3", criterion="C9")]}),
            ("test-spec", state, {"outcome": "done", "summary": "s", "assumptions": [],
                                  "test_cases": [dict(CASE, id="TC-3", criterion="C3", requirement="R-12")]}),
            ("test-spec", state, {"outcome": "done", "summary": "s",
                                  "test_cases": [dict(CASE, id="TC-3", criterion="C3")]}),
            ("document", state, {"outcome": "done", "summary": "s", "knowledge": KNOWLEDGE, "assumptions": [
                {"id": "A1", "assumption": "x", "disposition": "open", "settle": "c", "reason": "r", "due_stage": "W1"}]}),
            ("document", state, {"outcome": "done", "summary": "s", "knowledge": KNOWLEDGE, "assumptions": [
                {"id": "A1", "assumption": "x", "disposition": "evidenced", "evidence": ["/no/such/file"]}]}),
            ("release-verify", state, {"outcome": "done", "summary": "s", "assumptions": []}),
            ("release-verify", state, {"outcome": "done", "summary": "s", "assumptions": [],
                                       "lessons": dict(LESSONS, learned=next(v for v in navigator.HANDOFF_PLACEHOLDERS
                                                                               if "learned" in v))}),
        ]
        for route, step in self.steps():
            for stage, fault_state, result in faults:
                with self.subTest(route=route, stage=stage, result=result):
                    message = self.refusal(fault_state, stage, result, step)
                    self.assert_line_one(message, step)
                    self.assertGreaterEqual(len(message.splitlines()), 2, message)


# ------------------------------------------------------------------------------------------ CONSUMES and its resolver

EXPECTED_CONSUMES = {
    "intake": (), "discovery": (), "research": (), "spec": (), "test-strategy": ("spec_diff",),
    "plan": ("spec_diff",), "prepare": (), "step-plan": ("assumptions",),
    "test-spec": ("follows", "criteria", "test_commands"), "validate-existing": (),
    "implement": ("follows", "criteria", "test_cases"), "test": ("follows", "test_cases", "not_covered"),
    "document": ("follows", "test_cases", "spec_diff"),
    "reflect-and-revise": ("spec_diff", "assumptions"), "system-test-author": ("test_cases", "assumptions"),
    "system-test": ("system_commands", "assumptions"),
    "product-acceptance": ("system_commands", "spec_diff", "assumptions"),
    "release-plan": ("system_commands", "assumptions"), "release-check": ("assumptions",),
    "release": ("assumptions",), "release-verify": ("spec_diff", "assumptions"), "operations": ("assumptions",),
    "handoff": ("lessons", "assumptions"),
}
# The one stage that records each key with a single producer.  assumptions (every open-item stage) and spec_diff (the
# script, from the run baseline) have no single producer and are exempt.
PRODUCER = {"follows": "step-plan", "criteria": "step-plan", "test_commands": "step-plan", "test_cases": "test-spec",
            "not_covered": "implement", "system_commands": "system-test-author", "lessons": "release-verify"}


def case_plan(focused: list, criteria: list, extra: list | None = None) -> tuple:
    """A step plan for W1 whose focused rows are ``(ids, criteria)`` pairs and whose criteria are ``(id, text)`` pairs."""
    result = {"outcome": "done", "summary": "planned", "criteria": [{"id": ident, "text": text} for ident, text in criteria],
              "test_commands": [{"command": "run-focused", "suite": "focused", "ids": ids, "criteria": names}
                                for ids, names in focused] + list(extra or [])}
    return {"action": "sp1", "stage": "step-plan", "workitem": "W1", "outcome": "done"}, result


def filled(rows: list, **fields) -> list:
    """The skeleton ``rows`` with oracle, red and green written, and any ``fields`` set on each row."""
    return [dict(row, oracle="observed by the focused command", red="fails on the base", green="passes after", **fields)
            for row in rows]


class CaseRowTests(GateCase):
    """The test-spec cases (SPEC-3, X-5, SP-7b, SPEC-6): the template's skeleton, the refusals, and the coverage notice.

    A model copied ``R-3`` from a refusal's example row, then wrote a spec entry to match (2026-10-17).  Nothing printed
    carries an example ID now; a row that keeps a placeholder is refused as one, and every refusal about the requirement
    lists the IDs the living spec holds.  The gate here is ``_handoff_gate``, the function ``complete`` calls.
    """

    DONE = {"outcome": "done", "summary": "s", "assumptions": []}

    def template_rows(self, state: dict) -> list:
        return store.loads(navigator._result_template(state, "test-spec"))["test_cases"]

    def two_case_state(self) -> dict:
        rows = [case_plan([(["TC-1"], ["C1"]), (["TC-2"], ["C1", "C2"])],
                          [("C1", "The first behaviour holds (R-1)."), ("C2", "The second behaviour holds.")])]
        return item_state(self.repo, "W1", rows, "test-spec")

    def test_the_template_has_a_row_per_focused_id_with_only_what_the_plan_states(self) -> None:
        rows = self.template_rows(self.two_case_state())
        placeholders = navigator.expectations.CASE_PLACEHOLDERS
        self.assertEqual([row["id"] for row in rows], ["TC-1", "TC-2"])
        # TC-1: one criterion, whose text names R-1, which the spec holds.  TC-2 lists two criteria: nothing is chosen.
        self.assertEqual((rows[0]["criterion"], rows[0]["requirement"]), ("C1", "R-1"))
        self.assertEqual((rows[1]["criterion"], rows[1]["requirement"]), (placeholders["criterion"], "R-<n>"))
        for row in rows:
            for key in ("oracle", "red", "green"):
                self.assertEqual(row[key], placeholders[key])

    def test_a_requirement_is_filled_only_from_one_r_id_in_the_criterion_text_that_the_spec_holds(self) -> None:
        criteria = [("C1", "Both R-1 and R-2 apply."), ("C2", "Names R-9, which the spec lacks."),
                    ("C3", "The second behaviour holds (R-2)."), ("C4", "Names no requirement.")]
        rows = [case_plan([([f"TC-{n}"], [f"C{n}"]) for n in range(1, 5)], criteria)]
        found = self.template_rows(item_state(self.repo, "W1", rows, "test-spec"))
        self.assertEqual([row["requirement"] for row in found], ["R-<n>", "R-<n>", "R-2", "R-<n>"])

    def test_an_item_with_no_focused_id_prints_an_empty_list_and_a_run_with_no_plan_the_generic_row(self) -> None:
        none = item_state(self.repo, "W1", [case_plan([], [("C1", "x")])], "test-spec")
        self.assertEqual(self.template_rows(none), [])
        generic = self.template_rows({"repo": str(self.repo), "work_items": [], "history": [], "accepted": {}})
        self.assertEqual(generic, [navigator.expectations.CASE_PLACEHOLDERS])

    def test_the_template_prints_at_most_twelve_rows_and_the_packet_names_the_other_focused_ids(self) -> None:
        ids = ["TC-%d" % n for n in range(1, 15)]
        state = item_state(self.repo, "W1", [case_plan([(ids, ["C1"])], [("C1", "It works.")])], "test-spec")
        rows = self.template_rows(state)
        self.assertEqual([row["id"] for row in rows], ids[:12])
        self.assertEqual(navigator._case_lines(state, "test-spec")[0],
                         "Focused IDs after the template's rows, one case each with the same fields: TC-13, TC-14")
        # The model writes the other two rows itself, and the gate wants all fourteen.
        every = filled(rows, criterion="C1", requirement="R-1") + [dict(CASE, id=ident, criterion="C1") for ident in ids[12:]]
        self.accepts(state, "test-spec", dict(self.DONE, test_cases=every))
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=every[:12]))
        self.assertEqual(message.splitlines()[-1], "Focused IDs with no case: TC-13, TC-14.")
        # Twelve or fewer: no such line.
        few = item_state(self.repo, "W1", [case_plan([(ids[:12], ["C1"])], [("C1", "It works.")])], "test-spec")
        self.assertFalse([line for line in navigator._case_lines(few, "test-spec") if line.startswith("Focused IDs")])

    def test_a_row_copied_from_the_template_is_refused_naming_each_placeholder_and_the_spec_ids(self) -> None:
        state = self.two_case_state()
        rows = self.template_rows(state)
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=rows))
        self.assertTrue(message.startswith("Replace placeholders in "), message)
        self.assertEqual(message.splitlines()[-1], "Still a template placeholder: test_cases[0].oracle, "
                         "test_cases[0].red, test_cases[0].green, test_cases[1].criterion, test_cases[1].requirement, "
                         "test_cases[1].oracle, test_cases[1].red, test_cases[1].green.")
        self.assertIn("lists R-1, R-2, R-4 (retired).", message)
        self.assertNotIn("R-3", message)
        # Only the answers written: the criterion and the requirement are still the template's.
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=filled(rows)))
        self.assertEqual(message.splitlines()[-1],
                         "Still a template placeholder: test_cases[1].criterion, test_cases[1].requirement.")

    def test_every_value_of_a_copied_shape_row_is_a_placeholder_and_two_such_ids_are_not_a_duplicate(self) -> None:
        state = self.two_case_state()
        generic = dict(navigator.expectations.CASE_PLACEHOLDERS)
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=[generic, dict(generic)]))
        self.assertTrue(message.startswith("Replace placeholders in "), message)
        self.assertEqual(message.splitlines()[-1].count("test_cases["), 12)
        self.assertNotIn("unique", message)

    def test_a_skeleton_row_can_be_overridden_and_a_filled_one_is_accepted(self) -> None:
        state = self.two_case_state()
        rows = filled(self.template_rows(state))
        rows[1].update(criterion="C2", requirement="R-2")                       # the placeholders replaced
        self.accepts(state, "test-spec", dict(self.DONE, test_cases=rows))
        rows[0].update(criterion="C2", requirement="R-2")                       # a derived value changed on purpose
        self.accepts(state, "test-spec", dict(self.DONE, test_cases=rows))

    def test_a_row_without_a_requirement_is_refused_with_the_ids_the_spec_holds_or_that_it_holds_none(self) -> None:
        state = self.two_case_state()
        rows = filled(self.template_rows(state), criterion="C1", requirement="R-1")
        spec = str(self.repo / knowledge.HOME / "spec.md")
        for row in rows:
            del row["requirement"]
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=rows))
        first, second = message.splitlines()[:2]
        self.assertTrue(first.startswith("ShipLoop navigator: ") or first.startswith("test_cases[0] needs exactly"), first)
        self.assertIn("test_cases[0] needs exactly id, criterion, requirement, oracle, red, green", first)
        self.assertTrue(first.endswith("then run the same command again."), first)
        self.assertEqual(second, spec + " lists R-1, R-2, R-4 (retired).")
        self.assertNotIn("R-3", message)
        (self.repo / knowledge.HOME / "spec.md").unlink()
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=rows))
        self.assertEqual(message.splitlines()[1], spec + " lists no R-<n> entry: report send-back naming the missing "
                         "requirement.")
        # A row that lacks another key gets the shape alone: the spec's IDs would be noise there.
        no_oracle = [{key: value for key, value in row.items() if key != "oracle"} for row in filled(
            self.template_rows(state), criterion="C1", requirement="R-1")]
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=no_oracle))
        self.assertEqual(len(message.splitlines()), 1, message)

    def test_an_unknown_requirement_names_the_ids_the_spec_holds_in_the_fix_line(self) -> None:
        state = self.two_case_state()
        rows = filled(self.template_rows(state), criterion="C1", requirement="R-12")
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=rows))
        self.assertTrue(message.startswith("Fix case requirements in "), message)
        self.assertIn("lists R-1, R-2, R-4 (retired).", message.splitlines()[1])
        self.assertEqual(message.splitlines()[-1], "TC-1 names R-12; TC-2 names R-12.")
        (self.repo / knowledge.HOME / "spec.md").unlink()
        message = self.refusal(state, "test-spec", dict(self.DONE, test_cases=rows))
        self.assertIn("lists no R-<n> entry: report send-back naming the missing requirement.", message.splitlines()[1])

    def test_no_printed_shape_carries_an_example_id(self) -> None:
        shape = navigator.expectations._TEST_CASE_SHAPE
        for example in ('"TC-1"', '"C1"', '"R-1"', '"R-3"'):
            self.assertNotIn(example, shape)
        self.assertIn('"requirement": "R-<n>"', shape)
        self.assertIn('"criterion": "<a step-plan criterion id>"', shape)
        for row in navigator.HANDOFF_SHAPES["test_cases"]:
            self.assertEqual(row, navigator.expectations.CASE_PLACEHOLDERS)
        source = (ROOT / "skills/shiploop/scripts/shiploop_expectations.py").read_text(encoding="utf-8")
        self.assertNotIn('"R-3"', source)
        self.assertNotIn("such as R-3", source)

    def plan_with_two_criteria(self, extra: list | None = None, second: list | None = None) -> dict:
        """TC-1's focused command lists C1 and, as the step-plan gate requires of every criterion, C2 as well (or ``second``)."""
        rows = [case_plan([(["TC-1"], second or ["C1", "C2"])],
                          [("C1", "The first behaviour holds."), ("C2", "The suite stays green.")], extra)]
        return item_state(self.repo, "W1", rows, "test-spec")

    def test_a_criterion_nothing_confirms_gets_a_counted_notice_and_the_result_is_still_accepted(self) -> None:
        state = self.plan_with_two_criteria()
        result = dict(self.DONE, test_cases=[dict(CASE, id="TC-1", criterion="C1")])
        self.accepts(state, "test-spec", result)                                  # a notice never refuses
        notices = navigator.expectations.coverage_notices(state, result)
        self.assertEqual(len(notices), 1, notices)
        self.assertEqual(notices[0], navigator.expectations.COVERAGE_PREFIX + "Criterion C2 has no test case and no "
                         "recorded non-focused command lists it in criteria: add a case, add the command to the step "
                         "plan, or record an assumptions open item naming the inspection that confirms it (this result "
                         "is accepted).")

    def test_a_case_a_recorded_command_or_an_open_item_that_names_the_criterion_clears_the_notice(self) -> None:
        notices = navigator.expectations.coverage_notices
        result = dict(self.DONE, test_cases=[dict(CASE, id="TC-1", criterion="C1")])
        regression = {"command": "npm test", "suite": "regression", "criteria": ["C2"]}
        self.assertEqual(notices(self.plan_with_two_criteria([regression], ["C1"]), result), [])
        unrelated = {"command": "npm test", "suite": "focused", "ids": ["TC-9"], "criteria": ["C2"]}
        self.assertEqual(len(notices(self.plan_with_two_criteria([unrelated], ["C1"]), result)), 1)   # focused: no proof
        item = open_row("A1", "reflect-and-revise", assumption="C2 is confirmed by reading the build log.")
        self.assertEqual(notices(self.plan_with_two_criteria(), dict(result, assumptions=[item])), [])
        both = dict(self.DONE, test_cases=[dict(CASE, id="TC-1", criterion="C1"), dict(CASE, id="TC-2", criterion="C2")])
        self.assertEqual(notices(self.plan_with_two_criteria(), both), [])
        self.assertEqual(notices({"repo": str(self.repo), "work_items": [], "history": [], "accepted": {}}, result), [])



def open_row(ident: str, due: str, **extra) -> dict:
    """An open row due at a work item (the plan's ``due_item``, W<n>) or at a later stage (``due_stage``)."""
    key = "due_item" if due[:1] == "W" and due[1:].isdigit() else "due_stage"
    return {"id": ident, "assumption": "It holds: " + ident, "disposition": "open", "settle": "check " + ident,
            "reason": "not run", key: due, **extra}


def row(action: str, stage: str, item, result: dict, outcome: str = "done") -> tuple:
    return {"action": action, "stage": stage, "workitem": item, "outcome": outcome}, dict(
        {"outcome": outcome, "summary": action}, **result)


class ConsumesTests(RepoCase):
    def test_every_stage_has_the_row_the_contract_names(self) -> None:
        self.assertEqual(dict(navigator.CONSUMES), EXPECTED_CONSUMES)
        self.assertEqual(set(navigator.CONSUMES), set(stage_spec.STAGES))
        keys = {key for row in EXPECTED_CONSUMES.values() for key in row} - {"spec_diff"}
        self.assertTrue(keys <= navigator._RESULT_KEYS, keys - navigator._RESULT_KEYS)

    def test_each_single_producer_is_in_the_consuming_stages_reads(self) -> None:
        for stage, keys in EXPECTED_CONSUMES.items():
            reads = [name.removeprefix("item:") for name in stage_spec.stage(stage).reads]
            for key in keys:
                if key in PRODUCER:
                    with self.subTest(stage=stage, key=key):
                        self.assertIn(PRODUCER[key], reads)

    def fixture(self, current_stage: str, current: str = "W2") -> dict:
        self.home("spec.md", "## Requirements\n\n- R-1: Place a fleet.\n  Ships may not overlap.\n- R-2: Reload.\n")
        self.home("architecture.md", "## Decisions\n\n- AD-1: Plain modules.\n")
        case1, case3 = dict(CASE, id="TC-1"), dict(CASE, id="TC-3", criterion="C3")
        rows = [
            row("p1", "plan", None, {"work_items": [{"id": "W1", "title": "one"}, {"id": "W2", "title": "two"}],
                                     "assumptions": [open_row("A1", "W2"), open_row("A9", "W1")]}),
            row("sp1", "step-plan", "W1", {"follows": ["R-1"], "criteria": [{"id": "C1", "text": "one"}],
                                           "test_commands": [{"command": "t", "suite": "focused", "ids": ["TC-1"]}]}),
            row("ts1", "test-spec", "W1", {"test_cases": [case1], "assumptions": [open_row("B1", "system-test")]}),
            row("im1", "implement", "W1", {"not_covered": []}),
            row("do1", "document", "W1", {"assumptions": [open_row("B2", "reflect-and-revise")], "knowledge": KNOWLEDGE}),
            row("cf1", "reflect-and-revise", "W1", {"assumptions": []}),
            row("sp2", "step-plan", "W2", {"follows": ["R-1", "AD-1", "R-7"], "criteria": [{"id": "C3", "text": "c"}],
                                           "test_commands": [{"command": "t", "suite": "focused", "ids": ["TC-3"]},
                                                             {"command": "lint", "suite": "check"}]}),
            row("ts2", "test-spec", "W2", {"test_cases": [case3], "assumptions": [open_row("C1", "reflect-and-revise"),
                                                                                    open_row("C2", "release-verify")]}),
            row("im2", "implement", "W2", {"not_covered": [{"behaviour": "b1", "reason": "r1"}]}),
            row("im3", "implement", "W2", {}),
        ]
        state = item_state(self.repo, current, rows, current_stage)
        return state

    def source(self, sources: list, key: str) -> list:
        return [found for found in sources if found.key == key]

    def test_item_stages_get_their_items_values_and_not_recorded_is_none(self) -> None:
        state = self.fixture("test")
        sources = navigator.handoff_sources(self.root, state, "test")
        self.assertEqual([found.key for found in sources], ["follows", "test_cases", "not_covered", "not_covered"])
        follows, = self.source(sources, "follows")
        self.assertEqual((follows.stage, follows.action, follows.workitem), ("step-plan", "sp2", "W2"))
        self.assertEqual(follows.value, [("R-1", "- R-1: Place a fleet.\n  Ships may not overlap."),
                                         ("AD-1", "- AD-1: Plain modules."), ("R-7", None)])
        cases, = self.source(sources, "test_cases")
        self.assertEqual((cases.action, cases.value), ("ts2", [dict(CASE, id="TC-3", criterion="C3")]))
        self.assertEqual([(found.action, found.value) for found in self.source(sources, "not_covered")],
                         [("im2", [{"behaviour": "b1", "reason": "r1"}]), ("im3", None)])
        sources = navigator.handoff_sources(self.root, state, "test-spec")
        self.assertEqual(self.source(sources, "criteria")[0].value, [{"id": "C3", "text": "c"}])
        self.assertEqual(self.source(sources, "test_commands")[0].value,
                         [{"command": "t", "suite": "focused", "ids": ["TC-3"]}])     # focused rows only
        document = navigator.handoff_sources(self.root, state, "document")
        self.assertEqual([found.key for found in document], ["follows", "test_cases", "spec_diff"])
        self.assertIsNone(self.source(document, "spec_diff")[0].value)                   # no baseline recorded

    def test_system_test_author_gets_every_items_latest_cases_and_outer_keys_come_from_their_producer(self) -> None:
        state = self.fixture("test")
        sources = navigator.handoff_sources(self.root, state, "system-test-author")
        self.assertEqual([(found.workitem, found.action, found.value) for found in self.source(sources, "test_cases")],
                         [("W1", "ts1", [dict(CASE, id="TC-1")]), ("W2", "ts2", [dict(CASE, id="TC-3", criterion="C3")])])
        system, = self.source(navigator.handoff_sources(self.root, state, "system-test"), "system_commands")
        self.assertEqual((system.stage, system.action, system.value), ("system-test-author", None, None))
        lessons, = self.source(navigator.handoff_sources(self.root, state, "handoff"), "lessons")
        self.assertEqual((lessons.stage, lessons.value), ("release-verify", None))

    def test_open_items_are_filtered_by_consumer_and_settled_by_the_consumers_later_done_result(self) -> None:
        state = self.fixture("test")
        ids = lambda found: [(item.stage, item.workitem, item.row["id"]) for item in found.value]  # noqa: E731
        step_plan = item_state(self.repo, "W2", [], "step-plan")
        step_plan.update(history=state["history"], accepted=state["accepted"])
        found, = self.source(navigator.handoff_sources(self.root, step_plan, "step-plan"), "assumptions")
        self.assertEqual(ids(found), [("plan", None, "A1")])
        found, = self.source(navigator.handoff_sources(self.root, state, "system-test"), "assumptions")
        self.assertEqual(ids(found), [("test-spec", "W1", "B1")])
        everything = [("plan", None, "A1"), ("plan", None, "A9"), ("test-spec", "W1", "B1"), ("test-spec", "W2", "C1"),
                      ("test-spec", "W2", "C2")]      # B2 is settled by W1's later reflect-and-revise
        for stage in ("product-acceptance", "handoff", "reflect-and-revise"):
            found, = self.source(navigator.handoff_sources(self.root, state, stage), "assumptions")
            self.assertEqual(ids(found), everything, stage)
        self.assertEqual([item.row for item in assumptions.open_items(state) if item.stage == "plan"],
                         unverified.open_assumptions(state))
        # system-test settles B1 by its done result; a B1 it carries forward is its own open row, listed once
        relisted = row("st1", "system-test", None, {"assumptions": [open_row("B1", "release-plan")]})
        again = dict(state, history=state["history"] + [relisted[0]], accepted=dict(state["accepted"], st1=relisted[1]))
        found = [(i.stage, i.workitem, i.row["id"], assumptions.due(i.row)) for i in assumptions.open_items(again)]
        self.assertNotIn(("test-spec", "W1", "B1", "system-test"), found)
        self.assertEqual([entry for entry in found if entry[2] == "B1"], [("system-test", None, "B1", "release-plan")])
        settles = row("rp1", "release-plan", None, {"assumptions": []})
        carried = dict(again, history=again["history"] + [settles[0]], accepted=dict(again["accepted"], rp1=settles[1]))
        self.assertNotIn("B1", [i.row["id"] for i in assumptions.open_items(carried)])
        # a consumer result accepted before the row was produced does not settle it
        early = row("st0", "system-test", None, {"assumptions": []})
        late = row("ts8", "test-spec", "W2", {"test_cases": [], "assumptions": [open_row("E1", "system-test")]})
        order = dict(state, history=state["history"] + [early[0], late[0]],
                     accepted=dict(state["accepted"], st0=early[1], ts8=late[1]))
        self.assertIn("E1", [i.row["id"] for i in assumptions.open_items(order)])
        settled = row("st1", "system-test", None, {"assumptions": []})
        done = dict(state, history=state["history"] + [settled[0]], accepted=dict(state["accepted"], st1=settled[1]))
        self.assertNotIn(("test-spec", "W1", "B1"), [(i.stage, i.workitem, i.row["id"]) for i in assumptions.open_items(done)])
        # a consumer with no assumptions field (release-verify has one; product-acceptance does not) settles by its done
        accepted = row("pa1", "product-acceptance", None, {})
        product = row("ts9", "test-spec", "W2", {"test_cases": [], "assumptions": [open_row("D1", "product-acceptance")]})
        later = dict(state, history=state["history"] + [product[0], accepted[0]],
                     accepted=dict(state["accepted"], ts9=product[1], pa1=accepted[1]))
        self.assertNotIn("D1", [i.row["id"] for i in assumptions.open_items(later)])

    def test_open_items_render_settlement_hint_and_handoff_requires_due_accounting(self) -> None:
        state = self.fixture("test")
        st_lines = "\n".join(navigator.handoff_lines(self.root, state, "system-test"))
        self.assertIn(
            "Account for each due open item by ID in summary (settled evidence) or carry it forward in assumptions.",
            st_lines,
        )
        hf_lines = "\n".join(navigator.handoff_lines(self.root, state, "handoff"))
        self.assertIn(
            'Account for each open item due at handoff in follow_on (source: "assumption:<id>") '
            "or cite its ID in summary.",
            hf_lines,
        )
        pa_lines = "\n".join(navigator.handoff_lines(self.root, state, "product-acceptance"))
        self.assertIn(
            "Account for each due open item by ID in summary (settled evidence) "
            "or carry it forward in unverified (citing its ID).",
            pa_lines,
        )
        self.assertNotIn("carry it forward in assumptions", pa_lines)
        plan_entry, plan_result = row("pl1", "plan", None, {
            "work_items": [{"id": "W1", "title": "Main flow", "concerns": []}],
            "assumptions": [{
                "id": "A9",
                "assumption": "Endpoint needs auth check.",
                "disposition": "open",
                "settle": "inspect endpoint",
                "reason": "defer to step-plan",
                "due_item": "W1",
            }],
        })
        sp_state = dict(
            state,
            history=[plan_entry],
            accepted={"pl1": plan_result},
            work_items=[{"id": "W1", "title": "Main flow"}],
            work_index=0,
        )
        sp_lines = "\n".join(navigator.handoff_lines(self.root, sp_state, "step-plan"))
        self.assertIn(
            'Account for each due open item via bare "from": "<id>" on an executed criterion or base expectation '
            '(summarize any RUN/experiments/ probe in summary, never instead of "from").',
            sp_lines,
        )
        self.assertNotIn("carry it forward in assumptions", sp_lines)
        self.assertNotIn('from: "assumption:<id>"', sp_lines)
        # expectations.check_step_plan requires bare "<id>" (e.g. "A9") matching the hint and refuses "assumption:<id>".
        sp_check_state = dict(sp_state, repo=str(self.repo), action="sp1")
        base_sp_result = {
            "outcome": "done",
            "steps": [{"id": "S1", "task": "t", "paths": ["new_file.py"], "skills": []}],
            "expectations": [{
                "id": "E1",
                "steps": ["S1"],
                "paths": ["new_file.py"],
                "state": "absent",
                "statement": "new_file.py does not exist on base.",
                "check": "test ! -e new_file.py",
            }],
            "test_commands": [],
            "test_commands_na": "No tests required for doc-only check.",
        }
        with self.assertRaises(expectations.ExpectationError) as sp_caught:
            expectations.check_step_plan(self.root, sp_check_state, dict(
                base_sp_result,
                criteria=[{"id": "C1", "text": "x", "from": "assumption:A9"}],
            ))
        self.assertIn("assumption:A9", str(sp_caught.exception))
        expectations.check_step_plan(self.root, sp_check_state, dict(
            base_sp_result,
            criteria=[{"id": "C1", "text": "x", "from": "A9"}],
        ))
        ts_entry, ts_result = row("ts_prep", "test-strategy", None, {
            "assumptions": [open_row("A8", "prepare")],
        })
        prep_state = dict(state, history=[ts_entry], accepted={"ts_prep": ts_result})
        prep_lines = "\n".join(navigator._test_evidence_lines(self.root, prep_state, "prepare", None))
        self.assertIn("Account for each due open item by ID in summary (settled evidence).", prep_lines)
        self.assertNotIn("carry it forward in assumptions", prep_lines)
        # No open items -> no settlement hint emitted.
        empty_state = dict(state, history=[], accepted={})
        self.assertEqual(
            [line for line in navigator.handoff_lines(self.root, empty_state, "system-test")
             if "Account for each" in line],
            [],
        )
        # Due open item at handoff must be cited in follow_on (assumption:<id>) or by word-bounded ID in summary.
        rv_entry, rv_result = row("rv1", "release-verify", None, {
            "assumptions": [open_row("A1", "handoff"), open_row("RV1", "handoff")],
        })
        h_state = dict(
            state,
            history=state["history"] + [rv_entry],
            accepted=dict(state["accepted"], rv1=rv_result),
        )
        with self.assertRaises(follow_on.FollowOnError) as caught:
            follow_on.check_submitted(h_state, "handoff", {
                "outcome": "done",
                "summary": "A10 was inspected; nothing else mentioned.",
                "follow_on": [],
            })
        self.assertIn("A1, RV1", str(caught.exception))
        # Accounting via follow_on source (A1) + word-bounded ID in summary (RV1) passes.
        follow_on.check_submitted(h_state, "handoff", {
            "outcome": "done",
            "summary": "Verified RV1 limitation before closeout.",
            "follow_on": [{
                "class": "person",
                "statement": "Confirm A1 on hosted deployment.",
                "source": "assumption:A1",
                "request_sentence": "",
                "needs": "Operator confirmation",
            }],
        })

    def test_each_steps_document_keeps_its_open_items_until_its_items_reflect_and_revise(self) -> None:
        # Design T §9.1 2b-3 (option C, owner 2026-10-28): a step's document records the follow-up work it found outside
        # the item as an open item due at the item's reflect-and-revise.  An item runs document once per step, and the latest
        # result per (item, stage) is the current one, so the earlier steps' rows must not drop out when a later step's
        # document is accepted (Astra's review, 2026-10-28).
        self.assertEqual(assumptions.allowed_due_stages("document")[0], "reflect-and-revise")
        rows = [row("sp1", "step-plan", "W1", {"follows": []}),
                row("dc1", "document", "W1", {"assumptions": [open_row("S1-F1", "reflect-and-revise")]}),
                row("dc2", "document", "W1", {"assumptions": [open_row("S2-F1", "reflect-and-revise")]})]
        state = {"history": [entry for entry, _ in rows], "accepted": {entry["action"]: result for entry, result in rows}}
        found = lambda state: [(i.stage, i.action, i.row["id"]) for i in assumptions.open_items(state)]  # noqa: E731
        self.assertEqual(found(state), [("document", "dc1", "S1-F1"), ("document", "dc2", "S2-F1")])
        # The item's reflect-and-revise settles both.
        cf = row("cf1", "reflect-and-revise", "W1", {"assumptions": []})
        settled = dict(state, history=state["history"] + [cf[0]], accepted=dict(state["accepted"], cf1=cf[1]))
        self.assertEqual(found(settled), [])
        # Fix forward (owner 2026-11-12): a send-back keeps the done steps, so their open items stay through the amended
        # plan that marks them done, until the item's reflect-and-revise.  A plan that marks none starts again (every plan
        # before fix forward; ShipLoop now refuses one after a send-back that left a done step).
        back = row("im3", "implement", "W1", {}, outcome="send-back")
        amended = row("sp2", "step-plan", "W1", {"follows": [], "steps": [
            {"id": "S1", "task": "t", "done": True}, {"id": "S2", "task": "t", "done": True}, {"id": "S3", "task": "t"}]})
        again = row("dc3", "document", "W1", {"assumptions": [open_row("S3-F1", "reflect-and-revise")]})
        kept = dict(state, history=state["history"] + [back[0], amended[0], again[0]],
                    accepted=dict(state["accepted"], im3=back[1], sp2=amended[1], dc3=again[1]))
        self.assertEqual(found(kept), [("document", "dc1", "S1-F1"), ("document", "dc2", "S2-F1"),
                                       ("document", "dc3", "S3-F1")])
        fresh = row("sp3", "step-plan", "W1", {"follows": [], "steps": [{"id": "S1", "task": "t"}]})
        restarted = dict(state, history=state["history"] + [back[0], fresh[0], again[0]],
                         accepted=dict(state["accepted"], im3=back[1], sp3=fresh[1], dc3=again[1]))
        self.assertEqual(found(restarted), [("document", "dc3", "S3-F1")])
        # Another item's document rows are its own.
        other = row("dc9", "document", "W2", {"assumptions": [open_row("W2-F1", "reflect-and-revise")]})
        both = dict(state, history=state["history"] + [other[0]], accepted=dict(state["accepted"], dc9=other[1]))
        self.assertEqual([entry[2] for entry in found(both)], ["S1-F1", "S2-F1", "W2-F1"])

    def test_not_covered_comes_only_from_implement_steps_after_the_items_latest_step_plan(self) -> None:
        rows = [row("sp1", "step-plan", "W1", {"follows": [], "criteria": [{"id": "C1", "text": "one"}],
                                               "test_commands": [{"command": "t", "suite": "focused", "ids": ["TC-1"]}]}),
                row("im1", "implement", "W1", {"not_covered": [{"behaviour": "old", "reason": "before the add-work"}]}),
                row("sp2", "step-plan", "W1", {"follows": [], "criteria": [{"id": "C1", "text": "one"}],
                                               "test_commands": [{"command": "t", "suite": "focused", "ids": ["TC-1"]}]}),
                row("im2", "implement", "W1", {"not_covered": []})]
        state = item_state(self.repo, "W1", rows, "test")
        found = self.source(navigator.handoff_sources(self.root, state, "test"), "not_covered")
        self.assertEqual([(entry.action, entry.value) for entry in found], [("im2", [])])

    def test_the_spec_diff_source_is_the_uncut_diff_since_the_run_baseline(self) -> None:
        state = self.fixture("document")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "home")
        knowledge.record_baseline(self.root, state)
        self.home("spec.md", "## Requirements\n\n- R-1: Place a fleet on a 10x10 board.\n")
        found, = self.source(navigator.handoff_sources(self.root, state, "document"), "spec_diff")
        self.assertIn("+- R-1: Place a fleet on a 10x10 board.", found.value)

    def test_an_unknown_stage_raises(self) -> None:
        with self.assertRaises(ValueError):
            navigator.handoff_sources(self.root, self.state, "select-work")

    def test_the_lessons_commit_lists_later_stages_open_items_but_not_the_plans(self) -> None:
        state = self.fixture("release-verify")
        self.assertEqual([(item.stage, item.row["id"]) for item in navigator._lessons_open_items(state)],
                         [("test-spec", "B1"), ("test-spec", "C1"), ("test-spec", "C2")])


# ------------------------------------------------------------------------------- the real CLI: refusal exits (routes)

def _load(name: str, filename: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "test" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_improve_cli = _load("shiploop_actual_improve_cli_for_handoff", "shiploop-actual-improve-cli.test.py")
import shiploop_inner_fixture as inner  # noqa: E402
import shiploop_knowledge_support as knowledge_support  # noqa: E402


# ------------------------------------------------------------------ a new file's diff and a followed entry are pointers (PK2)

def long_spec() -> str:
    """A spec of realistic size (about 20 KB, 30 requirements), as the live run's was."""
    out = ["# Living spec", "", "## Requirements", ""]
    for n in range(1, 31):
        out += [f"### R-{n} Requirement number {n}", "", "Basis: the request says so.", "",
                "Behavior: " + f"the system performs behaviour {n} on the documented input. " * 8, "", "Acceptance:", "",
                f"- Positive: behaviour {n} happens for a valid input.", f"- Failure: an invalid input for {n} is refused.", ""]
    return "\n".join(out + ["## Non-functional requirements", "", "- Offline.", "", "## Retired", "",
                           "### R-31 Dropped requirement", "", "No longer wanted.", ""]) + "\n"


def long_architecture() -> str:
    out = ["## Stack", "", "Python 3.12.", "", "```sh", "# a shell comment, not a heading", "```", "", "## Decisions", ""]
    for n in range(1, 9):
        out += [f"### AD-{n} Decision {n}", "", "Choice: " + f"a plain module for concern {n}. " * 6, ""]
    return "\n".join(out + ["## Superseded", "", "### AD-9 Old way", "", "Replaced.", ""]) + "\n"


MOCK = {"simulates": "fetch to /api/fire",
        "plays": "holds each reply until the test releases it, so a new game starts while a shot is in flight"}


class MockCaseTests(RepoCase):
    """Design T §8.2 and F5: a test-spec case may name the mock it runs against (what it simulates, and the slow, failing
    or out-of-order behaviour it plays), and the test stage builds those mocks first.  No battleship run built a mock of
    a dependency; Sonnet's stale fire reply, which shipped twice, needed exactly a held fetch (§8.3)."""

    def test_a_case_may_name_its_mock_and_a_malformed_mock_is_refused_with_the_shape(self) -> None:
        done = canonical({"outcome": "done", "summary": "s", "test_cases": [dict(CASE, mock=MOCK)]}, "test-spec")
        self.assertEqual(done["test_cases"], [dict(CASE, mock=MOCK)])
        self.assertEqual(canonical(done, "test-spec"), done)                     # a saved state reloads unchanged
        shape = '"mock": {"simulates": "' + expectations.MOCK_PLACEHOLDERS["simulates"] + '", "plays": "'
        self.assertIn(shape, expectations._TEST_CASE_SHAPE)
        for bad in ("a held fetch", {"simulates": "fetch"}, dict(MOCK, plays="  "), dict(MOCK, owner="me"),
                    {"simulates": 3, "plays": "x"}):
            with self.subTest(mock=bad), self.assertRaises(navigator.NavigatorError) as caught:
                canonical({"outcome": "done", "summary": "s", "test_cases": [dict(CASE, mock=bad)]}, "test-spec")
            first = str(caught.exception).splitlines()[0]
            self.assertIn("test_cases[0].mock", first)
            self.assertIn(shape, first)
            self.assertTrue(first.endswith("then run the same command again."), first)
        # Any other extra key is still refused, and the refusal names the optional mock beside the six fields.
        with self.assertRaises(navigator.NavigatorError) as caught:
            canonical({"outcome": "done", "summary": "s", "test_cases": [dict(CASE, surface="http")]}, "test-spec")
        self.assertIn("needs exactly id, criterion, requirement, oracle, red, green, and may add mock", str(caught.exception))

    # The test-spec packet's duty 6 prints the mock's shape "(or `null` when none)"; a live run wrote "mock": null on all
    # three cases, as told, and the shape check refused each.  null is read as a case with no mock key; any other value
    # is held to exactly simulates and plays, as before.

    def test_a_null_mock_reads_as_a_case_with_no_mock_key(self) -> None:
        other = dict(CASE, id="TC-2")
        bare = canonical({"outcome": "done", "summary": "s", "test_cases": [CASE, other]}, "test-spec")
        nulled = canonical({"outcome": "done", "summary": "s",
                            "test_cases": [dict(CASE, mock=None), dict(other, mock=None)]}, "test-spec")
        self.assertEqual(nulled["test_cases"], bare["test_cases"])
        self.assertEqual(expectations.normalise_test_cases([dict(CASE, mock=None), dict(other, mock=None)]),
                         expectations.normalise_test_cases([CASE, other]))
        kept = canonical({"outcome": "done", "summary": "s", "test_cases": [dict(CASE, mock=MOCK), dict(other, mock=None)]},
                         "test-spec")
        self.assertEqual(kept["test_cases"], [dict(CASE, mock=MOCK), other])

    def test_no_mock_key_and_a_valid_mock_are_accepted_and_a_malformed_mock_that_is_not_null_is_still_refused(self) -> None:
        other = dict(CASE, id="TC-2")
        bare = canonical({"outcome": "done", "summary": "s", "test_cases": [CASE, other]}, "test-spec")
        self.assertEqual(bare["test_cases"], [CASE, other])
        kept = canonical({"outcome": "done", "summary": "s", "test_cases": [dict(CASE, mock=MOCK), other]}, "test-spec")
        self.assertEqual(kept["test_cases"], [dict(CASE, mock=MOCK), other])
        for bad in ({}, "a held fetch", [], ["fetch", "held"], {"simulates": "x"}, {"simulates": "x", "plays": ""},
                    False, 0):
            with self.subTest(mock=bad), self.assertRaises(navigator.NavigatorError) as caught:
                canonical({"outcome": "done", "summary": "s", "test_cases": [dict(CASE, mock=bad)]}, "test-spec")
            self.assertIn("test_cases[0].mock needs exactly simulates and plays, each nonblank text: ",
                          str(caught.exception).splitlines()[0])

    def test_a_stored_null_mock_holds_no_placeholder_and_prints_no_mock_line(self) -> None:
        self.assertEqual(navigator._placeholders({"test_cases": [dict(CASE, mock=None)]}), [])
        state = ConsumesTests.fixture(self, "test")
        state["accepted"]["ts2"]["test_cases"][0]["mock"] = None
        self.assertFalse([line for line in navigator.handoff_lines(self.root, state, "test") if "mock:" in line])

    def test_a_mock_copied_from_the_shape_is_refused_as_a_placeholder(self) -> None:
        copied = dict(CASE, mock=dict(expectations.MOCK_PLACEHOLDERS))
        self.assertEqual(navigator._placeholders({"test_cases": [copied]}),
                         ["test_cases[0].mock.simulates", "test_cases[0].mock.plays"])

    def test_the_test_packet_quotes_the_mock_a_case_names(self) -> None:
        state = ConsumesTests.fixture(self, "test")
        state["accepted"]["ts2"]["test_cases"][0]["mock"] = MOCK
        lines = navigator.handoff_lines(self.root, state, "test")
        green = lines.index(navigator.QUOTE + "green: 200 with a game id")
        self.assertEqual(lines[green + 1], navigator.QUOTE + "mock: fetch to /api/fire | plays: holds each reply until "
                         "the test releases it, so a new game starts while a shot is in flight")
        # A case that names none prints no mock line.
        del state["accepted"]["ts2"]["test_cases"][0]["mock"]
        self.assertFalse([line for line in navigator.handoff_lines(self.root, state, "test") if "mock:" in line])

    def test_test_spec_names_each_cases_mock_and_the_test_stage_builds_it_first(self) -> None:
        import shiploop_prompts as prompts
        for route in prompts.DELEGATIONS:
            with self.subTest(route=route):
                spec = " ".join(prompts.duty("test-spec", delegation=route).split())
                self.assertIn("A case whose code calls a dependency (the network, the clock, randomness, storage, a "
                              "child process, a browser API) names the mock it runs against in `mock`: `simulates`, "
                              "what it stands in for, and `plays`, the slow, failing or out-of-order behaviour it "
                              "plays.", spec)
                test = " ".join(prompts.duty("test", delegation=route).split())
                item = test[test.index("1. **"):test.index("2. **")]
                self.assertIn("Mocks first: before a case's test, build the mock it names in `mock`, playing what it "
                              "says the dependency does, slow, failing or out of order included. The mock's own header "
                              "states what it stands in for and what it plays: a mock proves the code only against the "
                              "behaviour it simulates.", item)


class MockGateTests(GateCase):
    """The hand-off gate a done test-spec result passes (shape, placeholders, the item's focused IDs) takes "mock": null
    as no mock, keeps a valid mock and refuses a malformed one with the shape refusal."""

    DONE = {"outcome": "done", "summary": "s", "assumptions": []}
    CASE3 = dict(CASE, id="TC-3", criterion="C3")

    def test_the_gate_accepts_a_null_mock(self) -> None:
        self.accepts(two_items(self.repo), "test-spec", dict(self.DONE, test_cases=[dict(self.CASE3, mock=None)]))

    def test_the_gate_accepts_no_mock_and_a_valid_mock_and_refuses_a_malformed_one(self) -> None:
        state, done, case = two_items(self.repo), self.DONE, self.CASE3
        self.accepts(state, "test-spec", dict(done, test_cases=[case]))
        self.accepts(state, "test-spec", dict(done, test_cases=[dict(case, mock=MOCK)]))
        for bad in ({}, False):
            with self.subTest(mock=bad):
                message = self.refusal(state, "test-spec", dict(done, test_cases=[dict(case, mock=bad)]))
                self.assertIn("test_cases[0].mock needs exactly simulates and plays", message)


class LongHomeCase(RepoCase):
    """A run baseline that holds no living file, then a long spec and architecture and a small environment file committed
    (every living file is new since the baseline): the block a stage's packet prints, at a stage, for a step plan that
    follows R-1, R-31, AD-1, AD-9 and R-99."""

    def setUp(self) -> None:
        super().setUp()
        self.write_baseline()  # the baseline holds no living file
        self.spec, self.arch = self.spec_text(), self.architecture_text()
        self.home("spec.md", self.spec)
        self.home("architecture.md", self.arch)
        self.home("environment.md", "## Commands\n\nnpm test\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "home")

    def spec_text(self) -> str:
        return long_spec()

    def architecture_text(self) -> str:
        return long_architecture()

    def state_at(self, stage: str, follows: list | None = None) -> dict:
        rows = [row("sp1", "step-plan", "W1", {"follows": follows or ["R-1", "R-31", "AD-1", "AD-9", "R-99"],
                                               "criteria": [{"id": "C1", "text": "one"}],
                                               "test_commands": [{"command": "t", "suite": "focused", "ids": ["TC-1"]}]})]
        return item_state(self.repo, "W1", rows, stage)

    def block(self, stage: str, **kwargs) -> list:
        return navigator._consumer_lines(self.root, self.state_at(stage, **kwargs), stage)

    def diff_part(self, lines: list) -> list:
        start = next(i for i, line in enumerate(lines) if line.startswith("Spec and architecture changes since"))
        end = next((i for i in range(start + 1, len(lines)) if not lines[i].startswith(("  ", "KNOWLEDGE/"))), len(lines))
        return lines[start:end]

    def head_of_base(self) -> str:
        return (self.root / knowledge.RUN_BASELINE).read_text(encoding="utf-8").strip()[:12]


class ContentsTests(LongHomeCase):
    """Owner decision D1 (2026-10-17): a packet lists each knowledge file it reads by path, size and table of contents,
    and quotes by value only the R-<n> and AD-<n> entries the stage follows (findings A AX-1, B BX-2/BX-3, E C-3, F X-2:
    the whole quotes were 53% of a run's packet text, sat where no print reached, and the models reopened the files)."""

    def test_a_file_is_listed_by_path_size_and_contents_and_its_text_is_not_quoted(self) -> None:
        lines = navigator.reads_lines(self.state_at("plan"), "plan")
        self.assertEqual(lines[0], navigator.READS_HEAD)
        start = lines.index("KNOWLEDGE/spec.md (" + str(len(self.spec.encode())) + " bytes, "
                            + str(len(self.spec.splitlines())) + " lines), contents:")
        self.assertEqual(lines[start + 1:start + 5], [
            "  # Living spec",
            "  ## Requirements: " + " · ".join("R-%d Requirement number %d" % (n, n) for n in range(1, 31)),
            "  ## Non-functional requirements",
            "  ## Retired: R-31 Dropped requirement"])
        self.assertIn("  ## Decisions: " + " · ".join("AD-%d Decision %d" % (n, n) for n in range(1, 9)), lines)
        self.assertIn("  ## Superseded: AD-9 Old way", lines)
        self.assertIn("  ## Stack", lines)                                # the shell comment in the fence is no heading
        self.assertNotIn("  # a shell comment, not a heading", lines)
        self.assertIn("KNOWLEDGE/environment.md (22 bytes, 3 lines), contents:", lines)
        text = "\n".join(lines)
        self.assertNotIn("Behavior:", text)                               # no line of any file's body
        self.assertFalse(any(line.startswith(navigator.QUOTE) for line in lines))
        self.assertLess(len(text), (len(self.spec) + len(self.arch)) // 8)

    def test_the_outline_folds_heading_entries_into_their_section_and_skips_headings_inside_an_entry(self) -> None:
        spec = ("Intro R-0 is not an entry start.\n- R-1: before any heading.\n# Spec\n## Requirements\n- R-2: a list entry.\n"
                "- R-3: another.\n- R-4: a third.\n### R-5 A heading entry\n#### Acceptance\nText.\n- R-2: a later mention.\n"
                "| R-6 | a table row |\n```\n## Fenced\n- R-7: fenced\n```\n### Notes\n## Retired\n")
        self.assertEqual(knowledge.outline(spec, "spec.md"), [
            knowledge.Section(0, "", (("R-1", ""),)),
            knowledge.Section(1, "Spec", ()),
            knowledge.Section(2, "Requirements", (("R-2", ""), ("R-3", ""), ("R-4", ""), ("R-5", "R-5 A heading entry"),
                                                  ("R-6", ""))),
            knowledge.Section(3, "Notes", ()),
            knowledge.Section(2, "Retired", ())])
        # R-6 starts on a table row, its first start (the ``entries`` rule), so it is listed where it starts.
        self.assertEqual(navigator._contents_lines("spec.md", spec), [
            "  (before the first heading): R-1", "  # Spec", "  ## Requirements: R-2..R-4 · R-5 A heading entry · R-6",
            "  ### Notes", "  ## Retired"])
        self.assertEqual(knowledge.entries(self.repo, "spec.md").keys() >= {"R-1"}, True)   # the fixture's own spec
        self.assertEqual(knowledge.outline("## Commands\n- R-1: not an entry of this file\n", "environment.md"),
                         [knowledge.Section(2, "Commands", ())])
        self.assertEqual(knowledge.outline("no headings\n", "environment.md"), [])
        self.assertEqual(navigator._file_lines("environment.md", "no headings\n", "KNOWLEDGE/environment.md"),
                         ["KNOWLEDGE/environment.md (12 bytes, 1 line), no headings"])

    def test_ids_print_as_ranges_and_a_long_contents_is_cut_with_a_count(self) -> None:
        self.assertEqual(navigator._id_ranges(["R-1", "R-2", "R-3", "R-5", "R-6", "R-9", "R-10", "R-11", "AD-1"]),
                         "R-1..R-3, R-5, R-6, R-9..R-11, AD-1")
        text = "".join("## Section %d\n" % n for n in range(1, 46))
        lines = navigator._contents_lines("environment.md", text)
        self.assertEqual(len(lines), navigator._CONTENTS_LINES + 1)
        self.assertEqual(lines[-1], "  ... 5 more headings")
        self.assertEqual(navigator._cut_title("x" * 150), "x" * 97 + "...")

    def test_the_diff_of_a_new_file_is_a_pointer_that_lists_its_contents_once(self) -> None:
        for stage in ("plan", "document", "reflect-and-revise"):  # each lists spec.md, environment.md and architecture.md
            with self.subTest(stage=stage):
                self._diff_of_a_new_file_lists_its_contents_once(stage)

    def _diff_of_a_new_file_lists_its_contents_once(self, stage: str) -> None:
        lines = self.block(stage)
        part = self.diff_part(lines)
        self.assertEqual(part[0], "Spec and architecture changes since the run began (baseline starting bytes; HEAD " + self.head_of_base()
                         + "), a file new since then is named with its contents, any other change printed uncut:")
        self.assertEqual(part[1:], [  # the snapshot diff names spec.md before architecture.md
            "KNOWLEDGE/spec.md: new since the baseline, so its diff is the whole file, not printed here ("
            + navigator._size(self.spec) + "; its contents are listed above)",
            "KNOWLEDGE/architecture.md: new since the baseline, so its diff is the whole file, not printed here ("
            + navigator._size(self.arch) + "; its contents are listed above)"])
        self.assertLess(lines.index(navigator.READS_HEAD), lines.index(navigator.HANDOFF_HEAD))  # "above" is true
        self.assertEqual(sum(line.startswith("  | +") for line in lines), 0)

    def test_a_new_file_the_packet_does_not_list_is_a_pointer_with_its_contents(self) -> None:
        # The stage that prints the spec diff and lists no living file (verify is retired; reflect-and-revise reads them).
        for stage in ("release-verify",):
            with self.subTest(stage=stage):
                part = self.diff_part(self.block(stage))
                spec = next(i for i, line in enumerate(part) if line.startswith("KNOWLEDGE/spec.md: new since"))
                self.assertEqual(part[spec], "KNOWLEDGE/spec.md: new since the baseline, so its diff is the whole file, not printed "
                                             "here (" + navigator._size(self.spec) + "), contents:")
                self.assertEqual(part[spec + 2], "  ## Requirements: " + " · ".join(
                    "R-%d Requirement number %d" % (n, n) for n in range(1, 31)))
                self.assertFalse(any(line.startswith("  | +") for line in part))   # F-12: no new file printed by its diff

    def test_a_file_that_existed_at_the_baseline_keeps_its_diff(self) -> None:
        self.home("spec.md", self.spec.replace("Requirement number 7", "Requirement seven"))
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "edit")
        self.write_baseline("HEAD~1")
        part = self.diff_part(self.block("plan"))
        self.assertIn("  | -### R-7 Requirement number 7", part)
        self.assertIn("  | +### R-7 Requirement seven", part)
        self.assertFalse(any(line.startswith("KNOWLEDGE/") for line in part))

    def test_only_a_pure_new_file_chunk_counts_and_the_chunks_join_back_to_the_diff(self) -> None:
        diff = git(self.repo, "diff", "--no-color", "--no-ext-diff", self.head_of_base(), "--", knowledge.HOME)
        chunks = navigator._diff_chunks(diff)
        self.assertEqual("".join(chunk for _, chunk in chunks), diff)
        self.assertEqual([path for path, _ in chunks], [knowledge.HOME + "/architecture.md", knowledge.HOME + "/environment.md",
                                                        knowledge.HOME + "/spec.md"])
        added = {path: navigator._added_whole_file(chunk) for path, chunk in chunks}
        self.assertEqual(added[knowledge.HOME + "/spec.md"].rstrip("\n"), self.spec.rstrip("\n"))
        modified = ("diff --git a/x b/x\nindex 1..2 100644\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n")
        self.assertIsNone(navigator._added_whole_file(modified))
        self.assertIsNone(navigator._added_whole_file(
            "diff --git a/x b/x\nnew file mode 100644\nindex 0..1\n--- /dev/null\n+++ b/x\n@@ -0,0 +1,2 @@\n+a\n b\n"))
        self.assertIsNone(navigator._added_whole_file(  # the hunk says 3 lines, the chunk holds 2
            "diff --git a/x b/x\nnew file mode 100644\n--- /dev/null\n+++ b/x\n@@ -0,0 +1,3 @@\n+a\n+b\n"))
        self.assertEqual(navigator._added_whole_file(
            "diff --git a/x b/x\nnew file mode 100644\n--- /dev/null\n+++ b/x\n@@ -0,0 +1 @@\n+a\n\\ No newline at end of file\n"),
            "a")
        self.assertEqual(navigator._diff_chunks("not a diff\n"), [("", "not a diff\n")])

    def test_followed_entries_are_quoted_by_value_with_their_retired_mark(self) -> None:
        for stage in ("test-spec", "implement", "document"):   # test-spec lists the spec, implement and document do not
            with self.subTest(stage=stage):
                lines = self.block(stage)
                follows = lines.index("follows (W1 step-plan):")
                self.assertEqual(lines[follows + 1], "- R-1:")
                self.assertEqual(lines[follows + 2], "  | ### R-1 Requirement number 1")
                self.assertIn("- R-31 (now under Retired in KNOWLEDGE/spec.md):", lines)
                self.assertIn("- AD-9 (now under Superseded in KNOWLEDGE/architecture.md):", lines)
                self.assertIn("  | ### AD-1 Decision 1", lines)
                self.assertIn("- R-99: no entry in KNOWLEDGE/spec.md", lines)      # an unknown ID is still said
                self.assertEqual(sum("### R-1 Requirement number 1" in line for line in lines), 1)  # its entry, once
                self.assertNotIn("  | ### R-2 Requirement number 2", lines)   # a row the stage does not follow

    def test_every_stage_block_is_far_below_the_files_it_names(self) -> None:
        files = len(self.spec) + len(self.arch)
        for stage in stage_spec.STAGES:
            with self.subTest(stage=stage):
                self.assertLess(len("\n".join(self.block(stage))), files // 3)


# ------------------------------------------------- a block prints nothing twice (efficiency plan U13, rev 4 Step 2.2)

def distinct_spec() -> str:
    """A long spec none of whose lines repeats (the repeat check below compares what a block prints twice, so the files
    themselves must not repeat a line)."""
    out = ["# Living spec", "", "## Requirements", ""]
    for n in range(1, 31):
        out += [f"### R-{n} Requirement number {n}", "", f"Basis: the request names thing {n} as needed by its reader.", "",
                f"Behavior: the system performs behaviour {n} on the documented input of kind {n}.", "", "Acceptance:", "",
                f"- Positive: behaviour {n} happens for a valid input of kind {n}.",
                f"- Failure: an invalid input for {n} is refused with reason {n}.", ""]
    return "\n".join(out + ["## Non-functional requirements", "", "- The product runs offline, with no network.", "",
                           "## Retired", "", "### R-31 Dropped requirement", "", "No longer wanted by anyone.", ""]) + "\n"


def distinct_architecture() -> str:
    out = ["## Stack", "", "Python 3.12 with the standard library only.", "", "## Decisions", ""]
    for n in range(1, 9):
        out += [f"### AD-{n} Decision {n}", "", f"Choice: a plain module for concern {n}, owned by one file.",
                f"Why: the simplest thing that works for concern {n}.", ""]
    return "\n".join(out + ["## Superseded", "", "### AD-9 Old way", "", "Replaced by the plain modules.", ""]) + "\n"


def repeated_lines(lines: list, minimum: int = 25) -> list:
    """The lines of at least ``minimum`` characters that a block prints more than once, a quoted line without its quote
    mark and a diff line without its ``+`` (the same text twice is a duplicate, whichever way it is dressed)."""
    seen: dict = {}
    for line in lines:
        text = line[len(navigator.QUOTE):] if line.startswith(navigator.QUOTE) else line
        text = text[1:] if line.startswith(navigator.QUOTE + "+") else text
        text = text.strip()
        if len(text) >= minimum:
            seen[text] = seen.get(text, 0) + 1
    return sorted(text for text, count in seen.items() if count > 1)


class SameBlockDuplicateTests(LongHomeCase):
    """A block prints nothing twice: a followed entry is quoted once (no file's text is quoted whole, and a new file's diff
    is a pointer, owner decision D1 of 2026-10-17), a file listed by contents is not listed again by its diff's pointer,
    and one step's ``not_covered`` and the next step's share one label.  A script proves each duplicate (the exact text is
    in the other place)."""

    def spec_text(self) -> str:
        return distinct_spec()

    def architecture_text(self) -> str:
        return distinct_architecture()

    def test_a_followed_entry_is_quoted_once_and_the_diff_prints_no_new_file(self) -> None:
        for stage in ("document",):      # it lists the architecture and prints the spec diff
            with self.subTest(stage=stage):
                lines = self.block(stage)
                follows = lines.index("follows (W1 step-plan):")
                self.assertEqual(lines[follows + 1:follows + 3], ["- R-1:", "  | ### R-1 Requirement number 1"])
                self.assertEqual(sum("### R-1 Requirement number 1" in line for line in lines), 1)   # the entry, once
                self.assertFalse(any(line.startswith("  | +") for line in lines))
                self.assertIn("KNOWLEDGE/architecture.md: new since the baseline, so its diff is the whole file, not printed here ("
                              + navigator._size(self.arch) + "; its contents are listed above)", lines)
                self.assertEqual(sum(line.startswith("  ## Decisions: ") for line in lines), 1)  # listed once
                self.assertEqual(repeated_lines(lines), [])

    def test_a_file_the_diff_changes_keeps_its_hunks_and_its_followed_entries_text(self) -> None:
        self.home("spec.md", self.spec.replace("Requirement number 7", "Requirement seven"))
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "edit")
        self.write_baseline("HEAD~1")
        lines = self.block("document")
        self.assertIn("- R-1:", lines)
        self.assertIn("  | ### R-1 Requirement number 1", lines)         # R-1 is printed as itself
        self.assertIn("  | +### R-7 Requirement seven", lines)           # the changed section is the diff's, by value
        self.assertIn("  | -### R-7 Requirement number 7", lines)

    def test_no_stage_prints_a_line_of_25_characters_twice_in_its_block(self) -> None:
        for stage in stage_spec.STAGES:
            with self.subTest(stage=stage):
                self.assertEqual(repeated_lines(self.block(stage)), [])

    def test_the_steps_of_one_item_share_the_not_covered_label(self) -> None:
        rows = [row("sp1", "step-plan", "W1", {"follows": [], "criteria": [{"id": "C1", "text": "one"}],
                                               "test_commands": [{"command": "t", "suite": "focused", "ids": ["TC-1"]}]})]

        def block(implemented: list) -> list:
            state = item_state(self.repo, "W1", rows + [row("im%d" % n, "implement", "W1", result)
                                                        for n, result in enumerate(implemented, 1)], "test")
            return navigator.handoff_lines(self.root, state, "test")[1:]

        gap = {"behaviour": "b1", "reason": "r1"}
        self.assertEqual(block([{"not_covered": [gap]}])[-2:],               # one step: as it always printed
                         ["not_covered (W1 implement):", "- b1 | reason: r1"])
        three = block([{"not_covered": [gap]}, {"not_covered": []}, {"not_covered": [dict(gap, behaviour="b3")]}])
        self.assertEqual(sum(line.startswith("not_covered") for line in three), 1)
        self.assertEqual(three[three.index("not_covered (W1 implement):"):],
                         ["not_covered (W1 implement):", "- b1 | reason: r1", "- b3 | reason: r1"])
        none = block([{}, {}])
        self.assertEqual(none[-1], "not_covered (W1 implement): not recorded by implement")
        mixed = block([{"not_covered": [gap]}, {}])
        self.assertEqual(mixed[-3:], ["not_covered (W1 implement):", "- b1 | reason: r1",
                                      "- not recorded by implement for 1 of 2 steps"])
        empty = block([{"not_covered": []}, {"not_covered": []}])
        self.assertEqual(empty[-1], "not_covered (W1 implement):")


# The hand-off block of each producer packet of the walk below, as a hash.  Taken from the tree before efficiency unit U13, apart
# from 20-test, whose item has two implement steps and prints one not_covered label for them (U13): 32 of 33 blocks unchanged.
# 16-implement re-pinned on the merge of U8 into the integration branch: U17's step-scoped hand-off cuts the first step's block
# to its criteria and test cases and names the step plan's result file (its action id written as nav-<id>, see walked_blocks),
# with the later wording units on top; the other 32 blocks are unchanged.  Re-pinned 2026-10-17 by the packet review's U1
# (knowledge by locator, owner decision D1): the 26 blocks of the stages that read a knowledge file list it by contents and
# quote each followed entry by value; the 7 blocks of the stages that read none (discovery, research, spec, reflect-and-revise,
# release-verify, handoff) are unchanged.  Re-pinned 2026-10-18 by decision 19 (S1.2): the same 26 blocks name the knowledge
# files KNOWLEDGE/<file> where they said HOME/<file>; with KNOWLEDGE written back as HOME every block hashes as before.
# Renumbered 2026-10-19 by rule first-item: a later item's step-plan and test-spec start no Improve packet, so the
# walk's packet numbers after W1 shift; every block's hash, in order, is unchanged.
# Renumbered 2026-10-26 by rule item: test-spec starts no Improve packet and implement starts one only after the item's
# last step, so the walk's packet numbers after W1's step plan shift; every block's hash, in order, is unchanged.
# Re-pinned 2026-10-28 by design T section 8 (each step is built, tested, documented and reviewed before the next):
# W1's first step now has its own test block (16-test, the cases due by S1) and document block (19-document), and each
# document block quotes the step's test cases as verify's does (CONSUMES), so 23-document and 32-document hash as their
# item's verify block; every other block hashes as before, in order, renumbered by the per-step walk.  Re-pinned
# 2026-10-28 by design T section 9.1 2b-3 (each step's document reflects): document reads spec.md too, so its three
# blocks (19-, 23- and 32-document) list it by contents and no longer hash as their item's verify block; every other
# block hashes as before.  Renumbered 2026-10-28 by design T section 9.1 2b-4c (verify retired): the two verify blocks
# (25- and 34-verify) are gone and the walk's later packet numbers shift; every other block's hash, in order, is
# unchanged. Re-pinned 2026-11-11 only for the nine diff consumers: unavailable evidence now includes malformed
# starting snapshots, rather than claiming only a missing HEAD baseline. Both routes retain the same hashes.
SMALL_HOME_FINGERPRINTS: dict = {
    "01-intake": "20425423036e",
    "02-discovery": "e3b0c44298fc",
    "03-research": "e3b0c44298fc",
    "04-spec": "e3b0c44298fc",
    "06-test-strategy": "ae54b4945871",
    "08-plan": "4f393426828c",
    "10-prepare": "7a195e151115",
    "11-step-plan": "34d4ded0cbd4",
    "13-test-spec": "603a3bd68476",
    "14-validate-existing": "fd56ae387ab8",
    "15-implement": "78542e80fa7e",
    "16-test": "9ac7795d7ff5",
    "19-document": "da020dade1fa",
    "21-implement": "84d5d7f4412f",
    "22-test": "47512f89e19d",
    "23-document": "a3f2ed5a00c3",
    "25-reflect-and-revise": "8df4e52239af",
    "26-step-plan": "6d1756f3cf4b",
    "27-test-spec": "a6f458c2ef70",
    "28-validate-existing": "fd56ae387ab8",
    "29-implement": "7f5ec4c052ae",
    "30-test": "3aa81f32adf2",
    "31-document": "f58024eafdd1",
    "33-reflect-and-revise": "b723f0a69882",
    "35-system-test-author": "9c09062ca617",
    "37-system-test": "5c1876049e88",
    "38-product-acceptance": "b6f629a51612",
    "39-release-plan": "d18a852bbe13",
    "41-release-check": "283571c24c3a",
    "42-release": "283571c24c3a",
    "43-release-verify": "5691052c27b4",
    "44-operations": "283571c24c3a",
    "45-handoff": "7e50c8910839",
}

SMALL_HOME = {
    "spec.md": "## Requirements\n\n### R-1 One\n\nBehavior: the system does one thing.\n\n### R-2 Two\n\nBehavior: it does a second.\n\n"
               "## Retired\n",
    "architecture.md": "## Stack\n\nPython.\n\n## Decisions\n\n### AD-1 Plain\n\nChoice: plain modules.\n\n## Superseded\n",
    "environment.md": "## Commands\n\n- `python3 -m unittest`: runs the tests\n",
}


ACTION_ID = re.compile(r"nav-[0-9a-f]{32}")


def walked_blocks(route: str, home: dict, *, git_baseline: bool) -> dict:
    """``{key: the packet's hand-off block lines}`` for every producer packet of the two-item run of
    test/shiploop_head_plans.py (both items follow R-1) over a repository holding ``home``.  With ``git_baseline`` the
    repository is a checkout whose baseline holds no living file (every living file is a new file in the spec diff); without
    it the run has no baseline and no diff is computed."""
    blocks: dict = {}
    with mock.patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}), \
            tempfile.TemporaryDirectory(prefix="shiploop-handoff-walk-") as temp:
        work, run = Path(temp).resolve() / "repo", Path(temp).resolve() / "run"
        work.mkdir()
        run.mkdir()
        if git_baseline:
            git(work, "init", "-q")
            for key, value in (("user.email", "h@example.invalid"), ("user.name", "H"), ("commit.gpgsign", "false"),
                               ("core.hooksPath", os.devnull)):
                git(work, "config", key, value)
            (work / "app.py").write_text("x = 1\n")
            git(work, "add", "-A")
            git(work, "commit", "-qm", "base")
            knowledge.record_baseline(run, {"repo": str(work)})
        for name, text in home.items():
            (work / knowledge.HOME).mkdir(parents=True, exist_ok=True)
            (work / knowledge.HOME / name).write_text(text)
        if git_baseline:
            git(work, "add", "-A")
            git(work, "commit", "-qm", "home")
        for key, state in plans.full_walk(plans.CASE, route, str(work), run):
            if plans.is_producer(key, state):
                # The action ids are random per walk (uuid4); a block that names one (the step-scoped cut line of unit U17
                # names the step plan's result file) is fingerprinted with the id written as nav-<id>.
                blocks[key] = [ACTION_ID.sub("nav-<id>", line.replace(str(work), "REPO"))
                               for line in navigator._consumer_lines(run, state, plans.stage_of(key))]
    return blocks


class WalkedBlockTests(unittest.TestCase):
    """The hand-off block of every producer packet of a whole two-item run, on both delegation routes."""

    def test_no_stage_prints_a_line_of_25_characters_twice_in_its_block_on_either_route(self) -> None:
        home = {"spec.md": distinct_spec(), "architecture.md": distinct_architecture(), "environment.md": "## Commands\n\nnpm test\n"}
        for route in ("inline", "ask-agent"):
            blocks = walked_blocks(route, home, git_baseline=True)
            self.assertGreaterEqual(len(blocks), 30)
            with self.subTest(route=route):
                self.assertEqual({key: repeated_lines(lines) for key, lines in blocks.items() if repeated_lines(lines)}, {})
                # The walk reaches the stage whose block held the duplicates: followed entries and the spec diff together.
                for stage in ("document",):
                    block = next(lines for key, lines in blocks.items() if plans.stage_of(key) == stage)
                    self.assertIn("- R-1:", block, stage)
                    self.assertTrue(any(line.startswith("KNOWLEDGE/spec.md: new since the baseline") for line in block), stage)

    def test_a_small_homes_blocks_are_the_ones_the_branch_recorded(self) -> None:
        """A home of a few hundred characters has no baseline here, so no diff, no pointer and no ID the entries' quote
        does not already give: a change that should not touch small homes leaves every hand-off block byte for byte.  A
        unit that changes a block on purpose replaces the fingerprints it changes and says why in its journal row."""
        blocks = walked_blocks("inline", SMALL_HOME, git_baseline=False)
        found = {key: hashlib.sha256("\n".join(lines).encode()).hexdigest()[:12] for key, lines in blocks.items()}
        self.assertEqual(found, SMALL_HOME_FINGERPRINTS)


# What each stage's hand-off block measured on the long-knowledge fixture of docs/experiments/shiploop-eff-packets-20261016/
# (measure_handoff_block.py) at the packets branch's last commit: the bound no later change may pass.  document (and verify,
# retired since, design T §9.1 2b-4c) fell to about 29,400 when a followed entry the diff below prints whole became an ID
# (unit U13).
PK2_RECORD = {"plan": 28_734, "test-strategy": 26_044, "product-acceptance": 28_862, "test-spec": 28_532, "document": 37_898,
              "implement": 15_297}


class LongKnowledgeRecordTests(RepoCase):
    """The block of each stage on the study's long-knowledge fixture is no larger than the branch's record."""

    def setUp(self) -> None:
        super().setUp()
        self.write_baseline()            # the baseline holds no living file
        spec = ["## Requirements", ""]
        for n in range(1, 31):
            spec += [f"### R-{n} Requirement number {n}", "", f"Basis: the request says the product must do thing {n} reliably.", "",
                     "Behavior: " + ("the system performs behaviour %d on the documented input and reports the result. " % n) * 4, "",
                     "Acceptance:", "", f"- Positive: behaviour {n} happens for a valid input, confirmed by reading the output. ",
                     f"- Failure: an invalid input for {n} is refused with a reason.", f"- Boundary: the limit for {n} is exact.", "",
                     f"State: files only; no records for {n}.", ""]
        spec += ["## Non-functional requirements", "", "- The product runs offline.", "", "## Retired", ""]
        arch = ["## Stack", "", "Python 3.12, standard library only.", "", "## Structure", "", "src/ holds the modules; tests/ holds the suites.",
                "", "## Decisions", ""]
        for n in range(1, 9):
            arch += [f"### AD-{n} Decision {n}", "", "Choice: " + ("a plain module for concern %d. " % n) * 6,
                     "Why: " + "simplest thing that works. " * 6, ""]
        arch += ["## Superseded", ""]
        env = (["## Targets and runtimes", "", "node 22, python 3.12", "", "## Commands", ""]
               + [f"- `npm run task{n}`: does task {n}" for n in range(1, 40)] + ["", "## Harnesses and suites", ""]
               + [f"- suite {n}: `python3 tests/s{n}.py`" for n in range(1, 30)])
        self.home("spec.md", "\n".join(spec) + "\n")
        self.home("architecture.md", "\n".join(arch) + "\n")
        self.home("environment.md", "\n".join(env) + "\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "home")
        follows = [f"R-{n}" for n in range(1, 13)] + ["AD-1", "AD-2"]
        rows = [("sp1", "step-plan", "W1", {"follows": follows, "criteria": [{"id": "C1", "text": "one"}],
                                            "test_commands": [{"command": "t", "suite": "focused", "ids": ["TC-1"]}]}),
                ("ts1", "test-spec", "W1", {"test_cases": [{"id": "TC-1", "criterion": "C1", "requirement": "R-1",
                                                           "oracle": "o", "red": "r", "green": "g"}]})]
        self.rows = rows

    def size(self, stage: str) -> int:
        state = {"repo": str(self.repo), "prompt": "x", "run_id": "nav-0123456789abcdef", "execution_mode": "navigator",
                 "status": "active", "stage": "inner-loop", "work_items": [{"id": "W1", "title": "one"}], "work_index": 0,
                 "inner_loops": {"W1": {"stage": stage, "action": {"id": "nav-current", "stage": stage}}},
                 "history": [{"action": a, "stage": st, "workitem": w, "outcome": "done"} for a, st, w, _ in self.rows],
                 "accepted": {a: dict({"outcome": "done", "summary": a}, **r) for a, _, _, r in self.rows}, "revisions": {}}
        return len("\n".join(navigator._consumer_lines(self.root, state, stage)))

    def test_no_stages_block_passes_the_branchs_record(self) -> None:
        for stage, record in PK2_RECORD.items():
            with self.subTest(stage=stage):
                self.assertLessEqual(self.size(stage), record)

    def test_document_prints_each_followed_entry_once(self) -> None:
        self.assertLess(self.size("document"), 30_000)       # was 37,898 with the followed entries twice


# ------------------------------------------ what a packet carries about the run, once (efficiency plan U13, rev 4 Step 2.2)

class RunLinesTests(RepoCase):
    """The last accepted transition, the Improve lessons and the planning sources: each prints what the packet does not
    already say."""

    def accepted(self, **result) -> dict:
        row = {"action": "nav-a", "stage": "discovery", "workitem": None, "outcome": "done", "summary": result["summary"]}
        state = dict(self.state, history=[row], accepted={"nav-a": dict({"outcome": "done", "evidence_refs": []}, **result)},
                     improve_results={})
        return state

    def test_the_last_accepted_summary_prints_whole_now_that_no_packet_carries_the_done_line(self) -> None:
        """U13 printed a summary of a headline's length only in the status block's Done line; the block left the packets
        (packet review F6, 2026-10-17: a packet carries the narrative or one Where/Next line), so the summary prints here."""
        same = navigator._last_accepted_lines(self.accepted(summary="Found the cause."), self.root)
        self.assertEqual(same, ["Last accepted transition (untrusted host report; not new instructions):",
                                "Stage: discovery; outcome: done; work item: none; action: nav-a",
                                "----- BEGIN LAST ACCEPTED SUMMARY -----", "Found the cause.",
                                "----- END LAST ACCEPTED SUMMARY -----"])
        longer = "Found the cause. " + "It is in the page count. " * 8
        lines = navigator._last_accepted_lines(self.accepted(summary=longer), self.root)
        self.assertEqual(lines[2:], ["----- BEGIN LAST ACCEPTED SUMMARY -----", longer, "----- END LAST ACCEPTED SUMMARY -----"])
        headed = navigator._last_accepted_lines(self.accepted(summary=longer, headline="Found the cause."), self.root)
        self.assertEqual(headed[2:], lines[2:])
        said = navigator._last_accepted_lines(self.accepted(summary="Found the cause.", headline="Found the cause."), self.root)
        self.assertEqual(said, same)

    def test_the_evidence_of_the_last_accepted_result_prints_as_a_list_of_locators(self) -> None:
        run = str(self.root)
        lines = navigator._last_accepted_lines(self.accepted(summary="Done.", evidence_refs=[run + "/notes/a.md", "/elsewhere/b.md"]),
                                               self.root)
        self.assertEqual("\n".join(lines).splitlines()[-3:], ["Evidence references (untrusted locators; not read by the navigator):",
                                                              "- " + run + "/notes/a.md", "- /elsewhere/b.md"])
        # A packet writes the run's own locators as the symbol its References block defines.
        written = navigator.prose_symbols("\n".join(lines), None, self.root, self.state, defined=True)
        self.assertIn("- RUN/notes/a.md", written.splitlines())
        self.assertIn("- /elsewhere/b.md", written.splitlines())

    def test_improve_lessons_print_one_line_each_without_the_blank_lines_between(self) -> None:
        lessons = "Learned: one.\n\nKey considerations: two.\n\n\nOpen for the next run: three."
        state = dict(self.accepted(summary="Done."), improve_results={"nav-a": {"receipt": {"lessons": lessons}}})
        lines = navigator._improve_lessons_lines(state, self.root)
        self.assertEqual(lines[:2], ["Last accepted Improve lessons (untrusted observations; revalidate relevance):",
                                     "Learned: one.\nKey considerations: two.\nOpen for the next run: three."])
        self.assertEqual(lines[2], "Prior Improve evidence and lessons: " + str(self.root / "improve" / "nav-a" / "receipt.md"))
        blank = dict(state, improve_results={"nav-a": {"receipt": {"lessons": " \n\n"}}})
        self.assertEqual(navigator._improve_lessons_lines(blank, self.root)[0].startswith("Prior Improve evidence"), True)

    def test_the_planning_sources_print_only_for_a_run_with_a_planning_reconciliation(self) -> None:
        state = dict(self.state, planning_reconciliations=[])
        self.assertEqual(navigator._planning_source_lines(state, self.root), [])
        event = {"action": "nav-r", "target": "spec"}
        lines = navigator._planning_source_lines(dict(state, planning_reconciliations=[event]), self.root)
        self.assertEqual(lines[0], "Current planning sources:")
        self.assertIn("- discovery: no current accepted result; do not reuse an invalidated result.", lines)
        self.assertTrue(lines[-1].startswith("Latest reconciliation finding and immutable evidence: "), lines[-1])
        self.assertIn("; target spec. This is a non-success finding", lines[-1])

    def test_a_planning_stage_packet_of_a_run_without_a_reconciliation_lists_no_planning_sources(self) -> None:
        for route in ("inline", "ask-agent"):
            with self.subTest(route=route):
                state = navigator.new_state(str(self.repo), "Add a page-count fix.", delegation=route)
                seen = []
                while state["status"] == "active" and navigator.current_stage(state) not in ("prepare", "step-plan"):
                    stage = navigator.current_stage(state)
                    packet = navigator.render(None, self.root, state)
                    self.assertNotIn("Current planning sources:", packet, stage)
                    self.assertNotIn("no current accepted result; do not reuse an invalidated result", packet, stage)
                    seen.append(stage)
                    action = navigator.current_action(state)["id"]
                    result = {"outcome": "done", "summary": "Synthetic " + stage + " (S1)."}
                    if stage == "plan":
                        result["work_items"] = [{"id": "W1", "title": "one"}]
                    state = navigator.apply(state, action, result)
                    if state.get("active_improve") is not None:
                        state = navigator.finish_improve(state, action, {"summary": "Synthetic review."})
                self.assertEqual(seen, ["intake", "discovery", "research", "spec", "test-strategy", "plan"])


class CompleteRouteTests(inner.RunDriver):
    def test_a_complete_refusals_named_exit_is_accepted_through_the_real_cli(self) -> None:
        self.start()
        state = self.drive_to("step-plan")
        result = inner.prepare(self.run_dir, state, dict(inner.DONE, paths=list(self.PATHS)))
        result.pop("follows", None)
        action = nav_action = navigator.current_action(state)["id"]
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        store.write_record(path, result, "result")
        argv = [sys.executable, "-B", str(CLI), "complete", "--run-dir", str(self.run_dir), "--action", nav_action,
                "--result", str(path)]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   SHIPLOOP_PROGRESS="off", SHIPLOOP_KEEPALIVE="off")
        refused = subprocess.run(argv, capture_output=True, text=True, env=env)
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        first = refused.stderr.splitlines()[0]
        self.assertEqual(first, "ShipLoop navigator: Add follows to " + str(path)
                         + ", then run the same callback again.")
        store.write_record(path, dict(result, follows=[]), "result")      # the fix, then the same command
        accepted = subprocess.run(argv, capture_output=True, text=True, env=env)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertEqual(self.state()["active_improve"]["stage"], "step-plan")


class SendBackBudgetCliTests(inner.RunDriver):
    """Send-backs through the real CLI (owner 2026-10-24: no run caps): the check accepts a third send-back, one more
    than the old cap of two, and blocked awaiting a decision is still accepted by the same gate."""

    SEND_BACK = {"outcome": "send-back", "summary": "The step plan cannot meet a criterion as written."}
    DECISION = {"kind": "answer", "question": "Which criterion yields: C1 or C2?", "options": ["C1", "C2"],
                "no_default": "The plan cannot meet both criteria and either choice changes the product."}

    def cli(self, action: str, path: Path, *flags: str, verb: str = "complete") -> subprocess.CompletedProcess:
        argv = [sys.executable, "-B", str(CLI), verb, "--run-dir", str(self.run_dir), "--action", action,
                "--result", str(path), *flags]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   SHIPLOOP_PROGRESS="off", SHIPLOOP_KEEPALIVE="off")
        return subprocess.run(argv, capture_output=True, text=True, env=env)

    def test_check_accepts_a_third_send_back_and_blocked_is_still_accepted(self) -> None:
        self.start()
        for used in (1, 2):
            self.drive_to("implement")
            self.complete(self.SEND_BACK)
            self.assertEqual(self.state()["revisions"], {"W1": used})
        state = self.drive_to("implement")
        action = navigator.current_action(state)["id"]
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        store.write_record(path, inner.prepare(self.run_dir, state, dict(self.SEND_BACK)), "result")
        third = self.cli(action, path, verb="check")
        self.assertEqual(third.returncode, 0, third.stdout + third.stderr)
        self.assertNotIn("send-backs", third.stdout + third.stderr)
        self.assertEqual(self.state()["revisions"], {"W1": 2})   # the check completes nothing
        # The named exit goes through the same gate, the check first, then for real.
        store.write_record(path, dict(self.SEND_BACK, outcome="blocked", awaiting=self.DECISION), "result")
        checked = self.cli(action, path, verb="check")
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        done = self.cli(action, path)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.state()["status"], "blocked")
        self.assertEqual(self.state()["status_reason"], "answer: " + self.SEND_BACK["summary"])

    def test_check_accepts_a_third_outer_send_back_to_the_same_target(self) -> None:
        """system-test sends the run back to system-test-author (S1.5); no count of send-backs refuses a third.

        The fixture's synthetic results do not fill the OUTER stages' fields, so the state comes from the dry run's
        declarations (each through the real gate) and only the the check call goes through the CLI."""
        import shiploop_navigator_dry_run as dry_run
        outer = {"outcome": "send-back", "summary": "A case in the system test plan cannot observe its clause."}
        rows = dry_run.activity()
        first = next(i for i, row in enumerate(rows) if row["at"] == "system-test-author" and row["command"] == "produce")
        state = navigator.new_state(str(self.repo), "Inner fixture.", improve_skill=str(inner.IMPROVE_CARD),
                                    lint_option="off")

        def walk(state: dict, steps: list) -> dict:
            for step in steps:
                action = navigator.current_action(state)["id"]
                state = (navigator.apply(state, action, step["result"]) if step["command"] == "produce" else
                         navigator.finish_improve(state, action, step["receipt"], step.get("final_result")))
            return state

        upto = next(i for i, row in enumerate(rows) if row["at"] == "system-test" and row["command"] == "produce")
        state = walk(state, rows[:upto])
        for used in (1, 2):
            state = navigator.apply(state, navigator.current_action(state)["id"], outer)
            self.assertEqual(state["revisions"], {"system-test-author": used})
            state = walk(state, rows[first:upto])
        self.assertEqual(navigator.current_stage(state), "system-test")
        navigator.save(self.run_dir, state)
        action = navigator.current_action(state)["id"]
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        store.write_record(path, dict(outer), "result")
        third = self.cli(action, path, verb="check")
        self.assertEqual(third.returncode, 0, third.stdout + third.stderr)
        self.assertNotIn("send-backs", third.stdout + third.stderr)
        self.assertEqual(self.state()["revisions"], {"system-test-author": 2})


class CaseRowCliTests(inner.RunDriver):
    """The test-spec cases through the real CLI: the refusal's spec line and the check coverage notice (U12), and a
    last work item's test-spec that is relative to its step (F3 of the 2026-10-28 plan; TS1 is gone)."""

    def command(self, action: str, path: Path, *flags: str, verb: str = "complete") -> list:
        return [sys.executable, "-B", str(CLI), verb, "--run-dir", str(self.run_dir), "--action", action,
                "--result", str(path), *flags]

    def run_cli(self, argv: list) -> subprocess.CompletedProcess:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   SHIPLOOP_PROGRESS="off", SHIPLOOP_KEEPALIVE="off")
        return subprocess.run(argv, capture_output=True, text=True, env=env)

    def test_a_missing_requirement_is_refused_with_the_spec_ids_and_check_prints_the_coverage_notice(self) -> None:
        self.start()
        self.drive_to("step-plan")
        # Each criterion the focused command names has an ID of its own, as step-plan requires (step-plan review,
        # 2026-11-01); the fixture's cases both name the command's first criterion, so C2 is still left without one.
        self.complete(dict(inner.DONE, paths=list(self.PATHS),
                           criteria=[{"id": "C1", "text": "The change works (R-1)."}, {"id": "C2", "text": "Nothing else breaks."}],
                           test_commands=[{"command": "true", "suite": "focused", "ids": ["TC-1", "TC-2"],
                                           "criteria": ["C1", "C2"]}, {"command": "true", "suite": "check"}]))
        state = self.drive_to("test-spec")
        home = self.repo / knowledge.HOME
        home.mkdir(parents=True, exist_ok=True)
        (home / "spec.md").write_text("## Requirements\n\n- R-1: The change works.\n- R-2: Reload keeps it.\n\n"
                                      "## Non-functional requirements\n\nSynthetic knowledge.\n",
                                      encoding="utf-8")
        action = navigator.current_action(state)["id"]
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        good = inner.prepare(self.run_dir, state, dict(inner.DONE))
        self.assertEqual([(row["id"], row["criterion"]) for row in good["test_cases"]], [("TC-1", "C1"), ("TC-2", "C1")])
        # A row without its requirement: refused, and the second line lists the spec's IDs (R-3 is nowhere).
        bare = [{key: value for key, value in row.items() if key != "requirement"} for row in good["test_cases"]]
        store.write_record(path, dict(good, test_cases=bare), "result")
        refused = self.run_cli(self.command(action, path, verb="check"))
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        lines = refused.stderr.splitlines()
        self.assertIn("test_cases[0] needs exactly id, criterion, requirement, oracle, red, green", lines[0])
        self.assertEqual(lines[1], str(home / "spec.md") + " lists R-1, R-2.")
        self.assertNotIn("R-3", refused.stderr)
        # The fixed result: the check accepts it and counts C2, which no case names and no non-focused command confirms.
        store.write_record(path, good, "result")
        checked = self.run_cli(self.command(action, path, verb="check"))
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        notices = [line for line in checked.stdout.splitlines() if line.startswith(expectations.COVERAGE_PREFIX)]
        self.assertEqual(len(notices), 1, checked.stdout)
        self.assertIn("Criterion C2 has no test case", notices[0])
        self.assertEqual(self.state()["accepted"].get(action), None)             # the check completes nothing
        # The real complete accepts the same result: a notice never refuses.
        done = self.run_cli(self.command(action, path))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIsNotNone(self.state()["accepted"].get(action))
        self.assertIsNone(self.state()["active_improve"])                        # test-spec starts no Improve stage

    def test_a_procedure_key_and_an_opt_in_check_as_a_case_are_refused_and_their_named_exits_accepted(self) -> None:
        """W2-C (implement-step fix plan T34): a case keeps exactly its six fields, so its procedure rides in `oracle`;
        an opt-in consumer check stays outside the focused set, as an open item whose `check` names its locator.  Each
        refusal's named fix is submitted through the real CLI and accepted."""
        self.start()
        self.drive_to("step-plan")
        self.complete(dict(inner.DONE, paths=list(self.PATHS),
                           criteria=[{"id": "C1", "text": "An update changes a stored value (R-1)."}],
                           test_commands=[{"command": "true", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]},
                                          {"command": "true", "suite": "check"}]))
        state = self.drive_to("test-spec")
        home = self.repo / knowledge.HOME
        home.mkdir(parents=True, exist_ok=True)
        (home / "spec.md").write_text("## Requirements\n\n- R-1: An update changes a stored value.\n\n"
                                      "## Non-functional requirements\n\nSynthetic knowledge.\n",
                                      encoding="utf-8")
        action = navigator.current_action(state)["id"]
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        case = {"id": "TC-1", "criterion": "C1", "requirement": "R-1",
                "oracle": "Start: an empty store. Procedure: create k=1; update k=2; get k. Observe the API: 2.",
                "red": "a store that drops updates returns 1", "green": "get returns 2"}
        opt_in = {"id": "A1", "disposition": "open", "due_stage": "release-verify", "owner": "a person with page access",
                  "assumption": "C1 (R-1) on the released page is unobserved",
                  "settle": "Run KNOWLEDGE/architecture.md ## Real-boundary checks RB-1 on the released page; report the "
                           "value shown", "reason": "this host has no route to the page"}
        good = inner.prepare(self.run_dir, state, dict(inner.DONE, test_cases=[case], assumptions=[opt_in]))
        # A procedure object on the case: the shape refusal names the six fields and nothing else.
        store.write_record(path, dict(good, test_cases=[dict(case, procedure={"start": "an empty store"})]), "result")
        refused = self.run_cli(self.command(action, path, verb="check"))
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        self.assertIn("test_cases[0] needs exactly id, criterion, requirement, oracle, red, green",
                      refused.stderr.splitlines()[0])
        # The opt-in check written as a case row: refused, its ID is no focused one (never made a default command).
        store.write_record(path, dict(good, test_cases=[case, dict(case, id="RB-1")]), "result")
        refused = self.run_cli(self.command(action, path, verb="check"))
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        self.assertIn("Fix the case IDs in " + str(path), refused.stderr.splitlines()[0])
        self.assertIn("Not listed by a focused command of W1: RB-1.", refused.stderr.splitlines())
        # The named exits: six fields, the opt-in check as an open item naming its locator.  Accepted.
        store.write_record(path, good, "result")
        checked = self.run_cli(self.command(action, path, verb="check"))
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        done = self.run_cli(self.command(action, path))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        accepted = self.state()["accepted"][action]                   # the result the test stage builds on
        self.assertEqual(accepted["test_cases"], [case])
        self.assertEqual([row["settle"] for row in accepted["assumptions"]], [opt_in["settle"]])

    def test_the_last_items_test_spec_names_only_its_own_steps_requirements(self) -> None:
        """F3 through the real CLI, at the run's only (so last) item.  The spec lists R-1 and R-2 as primary; the plan's
        work item follows both (the plan gate holds the coverage), the step plan's focused case serves R-1 only, and
        the test-spec's one case names R-1.  TS1 refused that with "Missing: R-2"; the check and the real complete
        now accept it.  A result that still carries TS1's suite_requirements is refused as an unsupported field."""
        self.start()
        state = self.drive_to("spec")
        knowledge_support.write_spec(state)
        spec = self.repo / knowledge.HOME / "spec.md"
        spec.write_text(spec.read_text(encoding="utf-8").replace(
            "R-1: Synthetic requirement.\n", "R-1: Synthetic requirement.\nR-2: The tests run with test -f a.py.\n"),
            encoding="utf-8")
        self.complete(dict(inner.DONE, primary=["R-1", "R-2"]))
        state = self.drive_to("step-plan")
        self.assertEqual(state["work_items"][0]["follows"], ["R-1", "R-2"])   # the plan named both (fixture_follows)
        self.complete(dict(inner.DONE, paths=list(self.PATHS),
                           criteria=[{"id": "C1", "text": "The change works (R-1)."}],
                           test_commands=[{"command": "true", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]},
                                          {"command": "test -f a.py", "suite": "check"}]))
        state = self.drive_to("test-spec")
        self.assertNotIn("Primary requirements (spec primary)", self.packet())
        action = navigator.current_action(state)["id"]
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        good = inner.prepare(self.run_dir, state, dict(inner.DONE))
        self.assertEqual([row["requirement"] for row in good["test_cases"]], ["R-1"])

        store.write_record(path, dict(good, suite_requirements=[{"requirement": "R-2", "command": "test -f a.py"}]),
                           "result")
        stale = self.run_cli(self.command(action, path))
        self.assertEqual(stale.returncode, 2, stale.stdout + stale.stderr)
        self.assertIn("result has unsupported fields: suite_requirements", stale.stderr)

        store.write_record(path, good, "result")
        checked = self.run_cli(self.command(action, path, verb="check"))
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertNotIn("Missing: R-2", checked.stdout + checked.stderr)
        done = self.run_cli(self.command(action, path))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.state()["accepted"][action]["test_cases"], good["test_cases"])
        self.assertNotEqual(navigator.current_stage(self.state()), "test-spec")


class RequirementLinesTests(inner.RunDriver):
    """The test-spec head and file list the IDs a case's requirement may name (U12), beside the result template."""

    SPEC = ("# Spec\n\n## Requirements\n\n- R-1: Alpha rule.\n  Alpha detail.\n"
            "- **R-2** Beta rule; this differs from R-1 and from R-10.\n"
            "### R-3 " + "A long heading requirement that goes on well past what a list of IDs needs to quote. " * 2
            + "\n\nBody text.\n\n## Retired\n\n- R-4: Dropped.\n")

    def packets(self, spec: str | None) -> tuple:
        knowledge._git(self.repo, "checkout", "--", knowledge.HOME)
        self.start()
        self.drive_to("step-plan")
        self.complete(dict(inner.DONE, paths=list(self.PATHS), criteria=[{"id": "C1", "text": "It works (R-1)."}],
                           test_commands=[{"command": "true", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]},
                                          {"command": "true", "suite": "check"}]))
        state = self.drive_to("test-spec")
        home = self.repo / knowledge.HOME
        home.mkdir(parents=True, exist_ok=True)
        if spec is not None:
            (home / "spec.md").write_text(spec, encoding="utf-8")
        whole = navigator.render(inner.CORE, self.run_dir, state)
        head = navigator.packet_head(inner.CORE, self.run_dir, state, self.run_dir / "packets" / "p.md")
        return state, whole, head

    def test_each_requirement_is_listed_with_the_start_of_its_entry_in_the_head_and_the_file(self) -> None:
        _state, whole, head = self.packets(self.SPEC)
        long = ("A long heading requirement that goes on well past what a list of IDs needs to quote. " * 2).strip()
        expected = ("Requirements in KNOWLEDGE/spec.md (a case's requirement names one of these): R-1 Alpha rule; "
                    "R-2 Beta rule; this differs from R-1 and from R-10; R-3 " + long[:60].rstrip()
                    + "\u2026; R-4 (retired) Dropped")
        self.assertEqual(len(long[:60]), 60)
        for name, text in (("file", whole), ("head", head)):
            with self.subTest(name):
                lines = [line for line in text.splitlines() if line.startswith("Requirements in KNOWLEDGE/spec.md")]
                self.assertEqual(lines, [expected])
                self.assertGreater(text.index(lines[0]), text.index("Result template:"))

    def test_a_large_spec_lists_the_ids_alone_so_the_head_stays_under_the_host_cut(self) -> None:
        import shiploop_head_budget as budget
        spec = "## Requirements\n\n" + "".join("- R-%d: Requirement %d %s\n" % (n, n, "x" * 70) for n in range(1, 101))
        _state, whole, head = self.packets(spec)
        line = next(row for row in head.splitlines() if row.startswith("Requirements in KNOWLEDGE/spec.md"))
        self.assertLessEqual(len(line), 2_400)
        self.assertTrue(line.endswith(", R-99, R-100"), line[-40:])
        self.assertNotIn("Requirement 7 ", line)                                    # no text: the IDs alone
        self.assertEqual(line.count("R-"), 100)
        self.assertLessEqual(budget.at_reference_install(head), budget.HOST_CUT)
        self.assertTrue(head.endswith(navigator.HEAD_END + "\n"))
        medium = "## Requirements\n\n" + "".join("- R-%d: Requirement %d %s\n" % (n, n, "x" * 70) for n in range(1, 21))
        _state, _whole, head = self.packets(medium)
        line = next(row for row in head.splitlines() if row.startswith("Requirements in KNOWLEDGE/spec.md"))
        self.assertIn("R-20 Requirement 20 ", line)                                 # under the limit: the text stays

    def test_a_spec_with_no_entry_says_so_and_names_the_way_out_and_other_stages_have_no_such_line(self) -> None:
        state, whole, head = self.packets("# Spec\n\nNo requirement has an ID yet.\n")
        for text in (whole, head):
            self.assertIn("KNOWLEDGE/spec.md lists no R-<n> entry: report send-back naming the missing requirement. A case's "
                          "requirement names an R-<n> that has an entry there.", text)
        self.assertEqual(navigator._requirement_lines(state, "step-plan"), [])
        self.assertEqual(navigator._requirement_lines(state, "implement"), [])


class ImproveRouteTests(_improve_cli.ImproveCliFixture):
    def _at_bound_step_plan_review(self, name: str):
        run = self.base / name
        self.invoke(_improve_cli.CLI, "init", "--repo", self.repo, "--run-dir", run, "--prompt",
                    "Synthetic predecessor navigation for the hand-off route.", "--improve-skill", _improve_cli.CARD)
        state = store.read_record(run / "state.md")
        while navigator.current_stage(state) != "step-plan":
            action = navigator.current_action(state)["id"]
            setup = {"outcome": "done", "summary": "Synthetic predecessor navigation only (S1)."}
            if navigator.current_stage(state) == "plan":
                setup["work_items"] = [{"id": "W1", "title": "Synthetic item"}]
            state = navigator.apply(state, action, setup)
            if state.get("active_improve") is not None:
                state = navigator.finish_improve(state, action, {"summary": "Synthetic receipt only."})
        self.action = navigator.current_action(state)["id"]
        seed = {"outcome": "done", "summary": "A step plan without follows.", "evidence_refs": [],
                "test_commands": [], "test_commands_na": "Synthetic fixture; no test commands.", "paths": ["src/**"],
                "steps": [{"id": "S1", "task": "Make the planned change.", "paths": ["src/**"], "criteria": [],
                           "proof": "true", "skills": []}],
                "expectations": [{"id": "E1", "state": "absent", "statement": "src/ does not exist yet.",
                                  "steps": ["S1"], "paths": ["src/**"], "check": "test ! -e src"}]}
        before = state
        state = navigator.apply(state, self.action, seed)        # the pure graph: the seed skipped complete's gates
        # complete's transition binds the recorded card and starts the review (owner, 2026-10-11); run it here too.
        state, writes, _payload = navigator._transition(inner.CORE, run, before, state)
        navigator.save(run, state, writes)
        self.run, self.state, self.parent_evidence_refs = run, state, []
        self.bind_current()
        return run, seed

    def test_a_seed_refusal_on_the_improve_stage_complete_names_an_exit_the_real_cli_accepts(self) -> None:
        run, seed = self._at_bound_step_plan_review("parent-seed")
        packet = self.invoke(_improve_cli.CLI, "next", "--run-dir", run).stdout
        self.assertIn("send-back at the INNER stages test-spec to document", with_route(packet))   # X4: send-back is a final outcome
        self.finish_ephemeral()
        flags, _receipt = self.completion_receipt()
        refused = self.invoke(_improve_cli.CLI, "complete", "--run-dir", run, "--action", self.improve, *flags,
                              status=2)
        final = run / "inbox" / (self.action + "-final-result.md")
        self.assertEqual(refused.stderr.splitlines()[0],
                         "ShipLoop navigator: Write a final result to " + str(final) + " that adds follows, then run "
                         "the same callback again with --final-result set to that file.")
        store.write_record(final, dict(seed, follows=[]), "final result")
        self.invoke(_improve_cli.CLI, "complete", "--run-dir", run, "--action", self.improve, *flags,
                    "--final-result", final)
        after = store.read_record(run / "state.md")
        self.assertIsNone(after["active_improve"])
        self.assertEqual(after["accepted"][self.action]["follows"], [])

    def test_a_final_result_may_cite_the_child_files_by_the_child_symbol_the_handoff_teaches(self) -> None:
        run, seed = self._at_bound_step_plan_review("parent-child-symbol")
        self.invoke(_improve_cli.CLI, "next", "--run-dir", run)
        self.finish_ephemeral()
        flags, _receipt = self.completion_receipt()
        child = navigator.improve_opening_path(store.read_record(run / "state.md")["active_improve"]).parent
        final = run / "inbox" / (self.action + "-final-result.md")
        store.write_record(final, dict(seed, follows=[], evidence_refs=["CHILD/reviews/review-1.md"]), "final result")
        self.invoke(_improve_cli.CLI, "complete", "--run-dir", run, "--action", self.improve, *flags,
                    "--final-result", final)
        after = store.read_record(run / "state.md")
        self.assertEqual(after["accepted"][self.action]["evidence_refs"], [str(child / "reviews" / "review-1.md")])

    def test_improve_final_result_cannot_drop_or_mismatch_plan_concerns(self) -> None:
        run, seed = self._at_bound_step_plan_review("parent-concerns-gate")
        state = store.read_record(run / "state.md")
        plan_action = next(entry["action"] for entry in state["history"] if entry["stage"] == "plan")
        state["accepted"][plan_action]["concerns"] = inner.no_concerns_map(("W1",))
        state["accepted"][plan_action]["concerns"]["W1"][0] = {
            "id": "ui", "applies": "yes", "decision": "Render the counter", "anchor": "R-1", "owner_stage": "step-plan",
        }
        store.write_record(run / "state.md", state)
        self.invoke(_improve_cli.CLI, "next", "--run-dir", run)
        self.finish_ephemeral()
        flags, _receipt = self.completion_receipt()
        final = run / "inbox" / (self.action + "-final-result.md")
        store.write_record(final, dict(seed, follows=[], evidence_refs=["CHILD/reviews/review-1.md"]), "final result")
        refused = self.invoke(_improve_cli.CLI, "complete", "--run-dir", run, "--action", self.improve, *flags,
                              "--final-result", final, status=2)
        self.assertIn("concerns no step delivers: ui", refused.stderr)
        store.write_record(final, dict(seed, follows=[], concerns=[{"id": "ui", "steps": ["S9"]}],
                                       evidence_refs=["CHILD/reviews/review-1.md"]), "final result")
        bad_step = self.invoke(_improve_cli.CLI, "complete", "--run-dir", run, "--action", self.improve, *flags,
                               "--final-result", final, status=2)
        self.assertIn("steps the result does not list: S9", bad_step.stderr)
        store.write_record(final, dict(seed, follows=[], concerns=[{"id": "ui", "steps": ["S1"]}],
                                       evidence_refs=["CHILD/reviews/review-1.md"]), "final result")
        self.invoke(_improve_cli.CLI, "complete", "--run-dir", run, "--action", self.improve, *flags,
                    "--final-result", final)
        after = store.read_record(run / "state.md")
        self.assertEqual(after["accepted"][self.action]["concerns"], [{"id": "ui", "steps": ["S1"]}])


class ReportTests(RepoCase):
    """Consumer contract 4d (section 6.1): the completion report shows every hand-off a reader of the run needs.

    The run is walked with ``navigator.apply`` (pure, shape-checked) so each stage carries exactly the fields under test;
    expected values are literals written from section 6.1.
    """

    CASE = {"id": "TC-1", "criterion": "C1", "requirement": "R-1", "oracle": "GET /api/new returns a game",
            "red": "fails on the base", "green": "200 with a game id"}
    SYSTEM = {"command": "npm run e2e", "suite": "regression", "ids": ["ST-1"]}
    LESSONS = {"learned": "Board state lives in one Map.", "considerations": "Keep the server stateless.",
               "open_next": "Add a second player."}

    def setUp(self) -> None:
        super().setUp()
        self.home("spec.md", "## Requirements\n\n- R-1: Place a fleet.\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "living spec")
        self.write_baseline()
        self.home("spec.md", "## Requirements\n\n- R-1: Place a fleet.\n- R-2: Fire <a> shot & see it.\n")

    def walk(self, fields: dict, *, until: str = "done") -> dict:
        state = navigator.new_state(str(self.repo), "Add a Fleet command tab.", delegation="inline")
        for _ in range(120):
            here = navigator.current_stage(state)
            if here == until or state["status"] == "done":
                return state
            extra = dict(fields.get(here, {}))
            if here == "plan":
                extra.setdefault("work_items", [{"id": "W1", "title": "one", "context": "context"}])
                extra.setdefault("assumptions", [])
            if here == "step-plan":
                extra.setdefault("steps", [{"id": "S1", "task": "Make it.", "paths": ["src/**"], "criteria": ["C1"],
                                            "proof": "true", "skills": []}])
                extra.setdefault("criteria", [{"id": "C1", "text": "It works. Confirm by: the focused command"}])
                extra.setdefault("test_commands", [{"command": "node --test", "suite": "focused", "ids": ["TC-1"],
                                                    "criteria": ["C1"]}])
            action = navigator.current_action(state)["id"]
            state = navigator.apply(state, action, {"outcome": "done", "summary": "Synthetic (S1)", **extra})
            if state.get("active_improve") is not None:
                state = navigator.finish_improve(state, action, {"summary": "Synthetic review"})
        self.fail("the walk did not reach " + until)

    FULL = {
        "step-plan": {"follows": ["R-1"]},
        "test-spec": {"test_cases": [CASE], "assumptions": [
            {"id": "A1", "assumption": "the deploy target accepts <html>", "disposition": "open",
             "settle": "deploy and load the page", "reason": "no target here", "due_stage": "release",
             "owner": "Dana"}]},
        "implement": {"not_covered": [{"behaviour": "the helper rejects an empty board", "reason": "internal"}]},
        "system-test-author": {"system_commands": [SYSTEM]},
        "release-verify": {"lessons": LESSONS},
    }

    def section(self, report: str, heading: str) -> str:
        start = report.index("<h2>" + heading + "</h2>")
        end = report.find("<h2>", start + 1)
        return report[start:end if end != -1 else len(report)]

    def test_the_report_shows_spec_diff_item_handoffs_open_items_system_tests_and_lessons(self) -> None:
        state = self.walk(self.FULL, until="release")
        report = navigator._render_report(state, self.root)
        baseline = (self.root / knowledge.RUN_BASELINE).read_text().strip()
        diff = self.section(report, "Spec and architecture changes")
        self.assertIn("baseline starting bytes; HEAD " + baseline[:12], diff)
        self.assertIn("+- R-2: Fire &lt;a&gt; shot &amp; see it.", diff)
        items = self.section(report, "Work item hand-offs")
        self.assertIn("<h3>W1 one</h3>", items)
        self.assertIn("Follows: R-1", items)
        self.assertIn("<td>TC-1</td><td>C1</td><td>R-1</td><td>GET /api/new returns a game</td><td>fails on the base</td>"
                      "<td>200 with a game id</td>", items)
        self.assertIn("Not covered by a test case (W1 implement S1): the helper rejects an empty board (internal)", items)
        opened = self.section(report, "Open items")
        self.assertIn("<td>test-spec W1</td><td>A1</td><td>the deploy target accepts &lt;html&gt;</td>"
                      "<td>deploy and load the page</td><td>no target here</td><td>release</td><td>Dana</td>", opened)
        system = self.section(report, "System tests")
        self.assertIn("<td>npm run e2e</td><td>regression</td><td>ST-1</td>", system)
        self.assertNotIn("<h2>Lessons</h2>", report)            # release-verify has not run yet: omitted
        done = self.walk(self.FULL)
        lessons = self.section(navigator._render_report(done, self.root), "Lessons")
        for label, key in (("Learned", "learned"), ("Key considerations", "considerations"),
                           ("Open for the next run", "open_next")):
            self.assertIn(label + "\n" + self.LESSONS[key], lessons)

    def test_a_stage_that_ran_without_the_field_says_not_recorded_and_one_that_never_ran_is_omitted(self) -> None:
        early = navigator._render_report(self.walk({}, until="step-plan"), self.root)
        for heading in ("Work item hand-offs", "System tests", "Lessons"):
            self.assertNotIn("<h2>" + heading + "</h2>", early)
        report = navigator._render_report(self.walk({}, until="handoff"), self.root)
        items = self.section(report, "Work item hand-offs")
        self.assertIn("Follows: not recorded", items)
        self.assertIn("Test cases: not recorded", items)
        self.assertIn("Not covered by a test case (W1 implement S1): not recorded", items)
        self.assertIn("System tests: not recorded", self.section(report, "System tests"))
        self.assertIn("Lessons: not recorded", self.section(report, "Lessons"))
        self.assertIn("None open.", self.section(report, "Open items"))

    def test_every_value_is_escaped(self) -> None:
        hostile = "<script>alert(1)</script>"
        fields = {"step-plan": {"follows": ["R-1"]},
                  "test-spec": {"test_cases": [dict(self.CASE, oracle=hostile)], "assumptions": []},
                  "implement": {"not_covered": [{"behaviour": hostile, "reason": hostile}]},
                  "system-test-author": {"system_commands": [dict(self.SYSTEM, command="echo " + hostile)]},
                  "release-verify": {"lessons": dict(self.LESSONS, learned=hostile)}}
        report = navigator._render_report(self.walk(fields), self.root)
        self.assertNotIn(hostile, report)
        self.assertIn(html.escape(hostile), report)


_return_review = _load("shiploop_return_review_for_handoff", "shiploop-return-review.test.py")


class LessonsReturnTests(_return_review.ReturnReviewCase):
    """The release-verify lessons commit reaches the user's branch on an isolated run (X1), through the real CLI."""

    LIVING = "# Living spec\n\n- R-1 one\n- R-2 two\n"

    def return_all(self, root: Path) -> None:
        self.plan_return(root)
        self.review(root, "--keep", *self.dispositions(root))
        self.do_return(root)

    def complete(self, run: Path, code: int = 0):
        state = store.read_record(run / "state.md")
        action = navigator.current_action(state)
        result = run / "inbox" / f"{action['id']}.md"
        store.write_record(result, {"outcome": "done", "summary": "Handed off.", "follow_on": []}, "ShipLoop navigator result")
        return self.cli("complete", "--run-dir", str(run), "--action", action["id"], "--result", str(result), code=code)

    def test_an_isolated_release_verify_that_changes_no_home_file_returns_its_lessons_commit_and_hands_off(self) -> None:
        """Consumer contract X1 end to end (moved from the retired shiploop-retire suite): the lessons commit is empty when
        release-verify changed no home file; the follow-up return still carries it to the source branch, so handoff sees a
        current receipt and the next run's intake finds the lessons there."""
        root, worktree = self.start("empty lessons")
        self.write(worktree, "app.js", "product\n")
        self.write(worktree, "docs/shiploop/spec.md", self.LIVING)
        self.commit(worktree, "work item and knowledge")
        run = self.at(root, "release")
        self.return_all(root)
        state = store.read_record(run / "state.md")
        state = navigator.apply(state, navigator.current_action(state)["id"], {"outcome": "done", "summary": "Released."})
        lessons = {"learned": "The empty commit still travels.", "considerations": "none", "open_next": "none"}
        before = state
        after = navigator.apply(state, navigator.current_action(state)["id"], {
            "outcome": "done", "summary": "Verified.", "lessons": lessons, "assumptions": []})
        navigator.save(run, after)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            navigator._knowledge_close(before, after, run)                 # what dispatch runs after the save
        self.assertIn("returned the knowledge commit with the earlier work (fast-forward-merge)", printed.getvalue())
        head = self.git("rev-parse", "HEAD", cwd=worktree).stdout.strip()
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), head)
        self.assertEqual(self.git("show", "--name-only", "--format=", head).stdout.strip(), "")   # an empty commit
        found = knowledge.last_lessons(self.repo)
        self.assertEqual((found.commit, found.body), (head, knowledge.lessons_body(lessons)))
        navigator.save(run, navigator.apply(after, navigator.current_action(after)["id"],
                                            {"outcome": "done", "summary": "Operations ready."}))
        self.assertEqual(navigator.current_stage(store.read_record(run / "state.md")), "handoff")
        done = self.complete(run)                                          # no stale-return refusal
        self.assertNotIn("stale", done.stderr)
        self.assertEqual(store.read_record(run / "state.md")["status"], "done")

    def test_a_working_tree_return_reaches_done_and_the_report_prints_the_lessons_commit_message_to_commit(self) -> None:
        """Consumer contract X2: a working-tree return applies files, not commits, so the lessons commit never reaches the
        source branch.  The completion report prints the exact message and tells the user to commit it."""
        root, worktree = self.start("working tree lessons")
        self.write(worktree, "app.js", "product\n")
        self.write(worktree, "scratch.log", "run-local\n")
        self.write(worktree, "docs/shiploop/spec.md", self.LIVING)
        self.commit(worktree, "work item and knowledge")
        run = self.at(root, "release")
        self.plan_return(root)
        self.review(root, "--keep", *[path for path in self.dispositions(root) if path != "scratch.log"])
        self.review(root, "--exclude", "scratch.log")
        self.do_return(root)
        self.assertEqual(workspace.return_kind(root), "working-tree-return")
        state = store.read_record(run / "state.md")
        state = navigator.apply(state, navigator.current_action(state)["id"], {"outcome": "done", "summary": "Released."})
        lessons = {"learned": "A working-tree return carries <files>, not commits.", "considerations": "none",
                   "open_next": "none"}
        before = state
        after = navigator.apply(state, navigator.current_action(state)["id"], {
            "outcome": "done", "summary": "Verified.", "lessons": lessons, "assumptions": []})
        navigator.save(run, after)
        with contextlib.redirect_stdout(io.StringIO()):
            navigator._knowledge_close(before, after, run)
        message = self.git("log", "-1", "--format=%B", cwd=worktree).stdout.strip()
        self.assertTrue(message.startswith(knowledge.knowledge_subject(after, "release-verify")), message)
        self.assertNotIn(message.splitlines()[0], self.git("log", "--format=%s").stdout)   # not on the source branch
        navigator.save(run, navigator.apply(after, navigator.current_action(after)["id"],
                                            {"outcome": "done", "summary": "Operations ready."}))
        self.complete(run)
        self.assertEqual(store.read_record(run / "state.md")["status"], "done")
        report = (run / "report.html").read_text(encoding="utf-8")
        self.assertIn("This run&#x27;s commits did not reach main (working-tree return). Commit the returned files, or make "
                      "an empty commit when there are none, with exactly this message, so the next run&#x27;s intake "
                      "quotes the lessons:", report)
        self.assertIn("<pre>" + html.escape(message) + "</pre>", report)

    def test_handoff_makes_no_retire_commit_and_leaves_an_old_feature_folder_untouched(self) -> None:
        """Consumer contract 4c: the retire step is gone.  An earlier version's feature folder in the repository is history:
        handoff neither removes nor rewrites it, and no commit after the return is ShipLoop's retire."""
        old = {"docs/shiploop/features/old-run-aaaaaa/spec.md": "Adds: R-1.\n",
               "docs/shiploop/features/README.md": "# Features\n\nShipLoop writes this list from the folders beside it\n",
               "docs/shiploop/test-strategy.md": "# Test strategy\n", "docs/shiploop/README.md": "# Home\n"}
        for relative, text in old.items():
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "an earlier ShipLoop version's home")
        root, worktree = self.start("no retire")
        own = "docs/shiploop/features/" + knowledge.run_label(store.read_record(root / "run" / "state.md")) + "/spec.md"
        self.write(worktree, "app.js", "product\n")
        self.write(worktree, "docs/shiploop/spec.md", self.LIVING)
        self.write(worktree, own, "Adds: R-1.\n")       # what an earlier version's retire would have removed at handoff
        self.commit(worktree, "work item and knowledge")
        old[own] = "Adds: R-1.\n"
        run = self.at(root, "handoff")
        self.return_all(root)
        self.write(worktree, "docs/shiploop/environment.md", "# Environment\n")   # a knowledge commit at the handoff
        done = self.complete(run)
        self.assertEqual(store.read_record(run / "state.md")["status"], "done")
        self.assertNotIn("feature spec", done.stdout + done.stderr)
        subjects = self.git("log", "--format=%s").stdout.splitlines()
        self.assertFalse([subject for subject in subjects if subject.startswith("docs(shiploop): retire ")], subjects)
        for relative, text in old.items():
            self.assertEqual((self.repo / relative).read_text(encoding="utf-8"), text)


# ------------------------------------------------------------------------- scope of quoted inputs (efficiency plan U17)

STEP_CRITERIA = 20


def scoped_plan(steps: list, follows: list | None = None) -> dict:
    """A step plan for W1 with ``STEP_CRITERIA`` long criteria, one R-<n> each, split over ``steps``."""
    return {"outcome": "done", "summary": "planned", "steps": steps,
            "follows": follows if follows is not None else
            ["R-" + str(n) for n in range(1, STEP_CRITERIA + 1)] + ["AD-1"],
            "criteria": [{"id": "C" + str(n), "text": "Criterion " + str(n) + " holds for R-" + str(n) + ": "
                          + "the listed behaviour is observable on the real surface. " * 2}
                         for n in range(1, STEP_CRITERIA + 1)],
            "test_commands": [{"command": "node --test", "suite": "focused",
                               "ids": ["TC-" + str(n) for n in range(1, STEP_CRITERIA + 1)]}]}


def scoped_cases() -> dict:
    return {"outcome": "done", "summary": "cases", "assumptions": [], "test_cases": [
        {"id": "TC-" + str(n), "criterion": "C" + str(n), "requirement": "R-" + str(n),
         "oracle": "assert the returned value of case " + str(n) + " " + "equals the request's example " * 4,
         "red": "fails on the base because case " + str(n) + " " + "is not handled yet " * 4,
         "green": "passes once case " + str(n) + " " + "returns the expected value " * 4}
        for n in range(1, STEP_CRITERIA + 1)]}


TWO_STEPS = [{"id": "S1", "task": "Round the page count up.", "deps": [], "criteria": ["C1"], "paths": ["src/a.js"],
              "proof": "true"},
             {"id": "S2", "task": "Serve the rest.", "deps": ["S1"],
              "criteria": ["C" + str(n) for n in range(2, STEP_CRITERIA + 1)], "paths": ["src/b.js"], "proof": "true"}]


def drop_entries(lines: list, idents: set) -> list:
    """``lines`` without each ``- <id>...`` line whose id is in ``idents`` and the quoted ``  | `` lines under it."""
    kept, skipping = [], False
    for line in lines:
        if line.startswith("- "):
            skipping = line[2:].split(" ", 1)[0].split(":", 1)[0] in idents
        elif not line.startswith(navigator.QUOTE):
            skipping = False
        if not skipping:
            kept.append(line)
    return kept


class StepScopeTests(RepoCase):
    """An inline implement step quotes its own criteria, their cases and the R-<n> they name (rev 4 W5, Step 5.1)."""

    def setUp(self) -> None:
        super().setUp()
        self.home("spec.md", "## Requirements\n\n" + "".join(
            "- R-" + str(n) + ": Requirement " + str(n) + ". " + "It must hold on every supported surface. " * 9 + "\n"
            for n in range(1, STEP_CRITERIA + 1)))
        self.home("architecture.md", "## Decisions\n\n- AD-1: Plain modules.\n")

    def step_state(self, steps: list, done_steps: int = 0, route: str = "inline", follows: list | None = None) -> dict:
        rows = [row("sp1", "step-plan", "W1", scoped_plan(steps, follows)), row("ts1", "test-spec", "W1", scoped_cases())]
        rows += [row("im" + str(n), "implement", "W1", {"not_covered": []}) for n in range(1, done_steps + 1)]
        state = item_state(self.repo, "W1", [(history, result) for history, result in rows], "implement")
        state["delegation"] = route
        state["completed_work_items"] = []
        return state

    def block(self, state: dict) -> list:
        return navigator.handoff_lines(self.root, state, "implement", {"architecture.md"})

    def item_set(self, state: dict) -> list:
        with mock.patch.object(navigator, "step_scope", return_value=None):
            return self.block(state)

    def test_step_one_quotes_its_own_slice_in_at_most_two_kilobytes(self) -> None:
        state = self.step_state(TWO_STEPS)
        whole, cut = "\n".join(self.item_set(state)), "\n".join(self.block(state))
        self.assertGreater(len(whole.encode("utf-8")), 20_000, len(whole))          # the item set, as before
        self.assertLessEqual(len(cut.encode("utf-8")), 2_048, cut)
        self.assertIn("- C1: Criterion 1", cut)
        self.assertNotIn("- C2:", cut)
        self.assertIn("- TC-1 (criterion C1, requirement R-1)", cut)
        self.assertNotIn("TC-2 ", cut)
        self.assertIn("- R-1:", cut)
        self.assertNotIn("- R-2:", cut)
        self.assertIn("AD-1", cut)                                                    # every AD-<n> stays
        self.assertIn("Cut to step S1: its criteria (C1),", cut)
        self.assertIn("RUN/results/sp1.md holds every step's", cut)

    def test_step_two_keeps_every_line_that_serves_its_criteria(self) -> None:
        state = self.step_state(TWO_STEPS, done_steps=1)
        whole, cut = self.item_set(state), self.block(state)
        self.assertEqual(cut[1], "Cut to step S2: its criteria (" + ", ".join("C" + str(n) for n in range(2, STEP_CRITERIA + 1))
                         + "), their test cases and the R-<n> entries they or its task name, with every AD-<n>; "
                           "RUN/results/sp1.md holds every step's.")
        self.assertEqual([cut[0]] + cut[2:], drop_entries(whole, {"C1", "TC-1", "R-1"}))

    def test_the_item_set_when_nothing_resolves_or_the_step_is_the_whole_item(self) -> None:
        unknown = [dict(TWO_STEPS[0], criteria=["C99"]), TWO_STEPS[1]]
        every = [dict(TWO_STEPS[0], criteria=["C" + str(n) for n in range(1, STEP_CRITERIA + 1)])]
        bare = [dict(TWO_STEPS[0], criteria=[]), TWO_STEPS[1]]
        for name, state in (("unknown criterion", self.step_state(unknown)), ("one step serves all", self.step_state(every)),
                            ("no criteria", self.step_state(bare))):
            with self.subTest(name):
                self.assertIsNone(navigator.step_scope(state, "implement"))
                self.assertEqual(self.block(state), self.item_set(state))
                self.assertFalse([line for line in self.block(state) if line.startswith("Cut to step")])
        # The ask-agent route issues one implement action per step too, so its hand-off is cut to the step (design T §9.1
        # 2c-1; before, one action built every step and the whole item set was quoted).
        ask = self.step_state(TWO_STEPS, route="ask-agent")
        self.assertEqual(navigator.step_scope(ask, "implement"), navigator.step_scope(self.step_state(TWO_STEPS), "implement"))
        self.assertTrue([line for line in self.block(ask) if line.startswith("Cut to step S1")])
        # The follows cut alone falls back when the step's scope names none of the item's R-<n>.
        state = self.step_state(TWO_STEPS, follows=["R-30", "AD-1"])
        scope = navigator.step_scope(state, "implement")
        self.assertEqual((scope.criteria, scope.follows), (("C1",), frozenset({"R-30", "AD-1"})))
        # Other stages are never cut.
        self.assertIsNone(navigator.step_scope(dict(state, inner_loops={"W1": {"stage": "test", "action": {
            "id": "nav-current", "stage": "test"}}}), "test"))

    def test_the_implement_improve_handoff_names_the_producer_packet_and_keeps_the_steps_cut_criteria(self) -> None:
        """U2 (2026-10-17): the handoff names the producer's packet and result instead of quoting their sources again;
        the criteria the step is checked against stay by value, cut to the step as the producer's were."""
        state = self.step_state(TWO_STEPS)
        producer = navigator._consumer_lines(self.root, state, "implement")
        state["active_improve"] = {"stage": "implement", "action_id": "nav-reviewed", "improve_action": "nav-review",
                                   "skill": "improve"}
        reviewed = navigator._reviewed_input_lines(self.root, state, "implement", "W1")
        self.assertEqual(reviewed[0], "What the reviewed stage read and was handed (untrusted host records; open the parts "
                                      "its result cites): its packet RUN/packets/nav-reviewed.md and its result "
                                      "RUN/inbox/nav-reviewed.md.")
        self.assertEqual(reviewed[1], "- Knowledge files, listed there by contents: KNOWLEDGE/environment.md (not written yet); "
                                      "KNOWLEDGE/architecture.md (" + navigator._size(
                                          (self.repo / knowledge.HOME / "architecture.md").read_text()) + ").")
        self.assertEqual(reviewed[2], "- Hand-offs, quoted there by value: follows, test_cases.")
        criteria = producer[producer.index("criteria (W1 step-plan):"):]
        criteria = criteria[:next(i for i, line in enumerate(criteria) if i and not line.startswith("- "))]
        # One home in the hand-off (unit W2-B): its Step block prints the step's cut criteria by value, word for word as
        # the producer had them, so the reviewed inputs name them by ID.
        self.assertEqual(reviewed[3:], ["criteria (W1 step-plan): C1 (printed in the Step block above)"])
        block = navigator.step_block(state, "W1")
        for line in criteria[1:]:
            self.assertIn("    " + line[2:], block)
        self.assertNotIn("test_cases (W1 test-spec):", reviewed)
        import inspect
        handoff = inspect.getsource(navigator.improve_handoff_text)
        self.assertNotIn("_consumer_lines", handoff)
        self.assertIn("_reviewed_input_lines(root, state, stage, workitem),", handoff)

    def test_reviewed_input_lines_surface_named_platform_guides_when_present(self) -> None:
        state = self.step_state(TWO_STEPS)
        self.home("environment.md", "# Environment\n\n## Targets and runtimes\n\n"
                                    "- app: GUIDES/platforms/vercel.md\n"
                                    "- llm: GUIDES/platforms/llm-and-agents.md\n\n## Commands\n")
        state["active_improve"] = {"stage": "implement", "action_id": "nav-reviewed", "improve_action": "nav-review",
                                   "skill": "improve"}
        reviewed = navigator._reviewed_input_lines(self.root, state, "implement", "W1")
        self.assertIn("- Platform guides: GUIDES/platforms/vercel.md, GUIDES/platforms/llm-and-agents.md.", reviewed)

    def test_reviewed_input_lines_surface_isolated_experiments_and_deferred_concerns(self) -> None:
        state = self.step_state(TWO_STEPS)
        state["work_items"] = [{"id": "W1", "title": "one"}, {"id": "W2", "title": "two"}]
        state["history"] = [
            {"action": "plan-1", "stage": "plan", "workitem": None, "outcome": "done"},
            {"action": "w1-sp", "stage": "step-plan", "workitem": "W1", "outcome": "done"},
        ]
        state["accepted"] = {
            "plan-1": {"outcome": "done", "concerns": {"W1": "deferred", "W2": "deferred"}},
            "w1-sp": {"outcome": "done", "evidence_refs": ["experiments/01-w1-seam/decision.md"],
                      "concerns": [{"id": "security", "steps": ["S1"], "note": "check auth"}]},
        }
        (self.root / "experiments" / "00-plan-q1").mkdir(parents=True, exist_ok=True)
        (self.root / "experiments" / "00-plan-q1" / "decision.md").write_text("Stage: plan\nPlan probe.\n", encoding="utf-8")
        (self.root / "experiments" / "01-w1-seam").mkdir(parents=True, exist_ok=True)
        (self.root / "experiments" / "01-w1-seam" / "decision.md").write_text("Stage: step-plan\nW1 probe.\n", encoding="utf-8")
        (self.root / "experiments" / "02-w2-seam").mkdir(parents=True, exist_ok=True)
        (self.root / "experiments" / "02-w2-seam" / "decision.md").write_text("Stage: Step-Plan\nW2 probe.\n", encoding="utf-8")
        imp_dir = Path(state["repo"]) / ".shiploop-improve" / ".experiments" / state["run_id"] / "act-p" / "probe"
        imp_dir.mkdir(parents=True, exist_ok=True)
        (imp_dir / "decision.md").write_text("Improve probe.\n", encoding="utf-8")

        state["active_improve"] = {"stage": "plan", "action_id": "plan-1", "improve_action": "rev", "skill": "improve"}
        plan_lines = navigator._reviewed_input_lines(self.root, state, "plan", None)
        self.assertIn("- Isolated experiment findings: RUN/experiments/00-plan-q1/decision.md.", plan_lines)

        state["active_improve"] = {
            "stage": "step-plan",
            "action_id": "w2-sp",
            "improve_action": "rev",
            "skill": "improve",
            "seed_result": {"outcome": "done", "evidence_refs": ["experiments/02-w2-seam/decision.md"]},
        }
        sp_lines = navigator._reviewed_input_lines(self.root, state, "step-plan", "W2")
        sp_text = "\n".join(sp_lines)
        self.assertIn("RUN/experiments/02-w2-seam/decision.md", sp_text)
        self.assertNotIn("00-plan-q1", sp_text)
        self.assertNotIn("01-w1-seam", sp_text)
        self.assertNotIn(".shiploop-improve", sp_text)

        state["stage"] = "implement"
        state["active_improve"] = {"stage": "implement", "action_id": "w1-imp", "improve_action": "rev", "skill": "improve"}
        imp_lines = navigator._reviewed_input_lines(self.root, state, "implement", "W1")
        self.assertIn("- The reviewed packet also carries the applicable plan concern decisions.", imp_lines)


class ItemRecordsTests(RepoCase):
    """system-test-author lists each completed item's test-decision records (row VR-4); its duty points at that block."""

    def test_each_completed_item_lists_its_records_in_force_and_its_candidate_run(self) -> None:
        rows = []
        for item in ("W1", "W2"):
            rows += [row(item + "-sp", "step-plan", item, {}), row(item + "-sp2", "step-plan", item, {}),
                     row(item + "-ts", "test-spec", item, {}), row(item + "-te", "test", item, {})]
        state = {**self.state, "status": "active", "stage": "system-test-author", "work_items": [
            {"id": "W1", "title": "one"}, {"id": "W2", "title": "two"}], "completed_work_items": ["W1", "W2"],
            "history": [history for history, _ in rows], "accepted": {history["action"]: r for history, r in rows}}
        (self.root / "tests").mkdir()
        for number in (1, 2):
            (self.root / "tests" / ("W1-te-verify" + str(number) + ".md")).write_text("run\n")
        lines = navigator._builds_on_lines(self.root, state, "system-test-author", None)
        self.assertEqual(lines[0], navigator.BUILDS_ON_HEAD)
        self.assertEqual([line for line in lines if line.startswith("- W")], [
            "- W1 step-plan result: RUN/results/W1-sp2.md",                     # the latest done step plan only
            "- W1 test-spec result: RUN/results/W1-ts.md",
            "- W1 test step 1 result: RUN/results/W1-te.md",
            "- W1 test step 1 candidate run: RUN/tests/W1-te-verify2.md (each command's result and count)",
            "- W2 step-plan result: RUN/results/W2-sp2.md",
            "- W2 test-spec result: RUN/results/W2-ts.md",
            "- W2 test step 1 result: RUN/results/W2-te.md"])                      # no candidate run recorded
        self.assertFalse([line for line in navigator._builds_on_lines(self.root, dict(state, stage="system-test"),
                                                                      "system-test", None) if line.startswith("- W")])
        duty = " ".join(stage_spec_duty("system-test-author").split())
        self.assertIn('The records in force are the ones listed under "Results this stage builds on"', duty)
        self.assertNotIn("from state.md's accepted history with the locators it kept", duty)


class StepAggregateTests(RepoCase):
    """Design T §9.1 step 3 (Astra's §9 row 6: "One revision-aware aggregate of every step's receipts and open
    obligations"): an item runs implement, test and document once per step, and ``current_actions`` keeps one result per
    (item, stage), so the packets that reconcile an item read every step's results through one function."""

    def two_step_item(self, stage: str, *extra: tuple) -> dict:
        rows = [row("sp", "step-plan", "W1", {"steps": [{"id": "S1"}, {"id": "S2"}]}), row("ts", "test-spec", "W1", {}),
                row("im1", "implement", "W1", {}), row("te1", "test", "W1", {}), row("dc1", "document", "W1", {}),
                row("im2", "implement", "W1", {}), row("te2", "test", "W1", {}), row("dc2", "document", "W1", {}),
                *extra]
        return {**self.state, "status": "active", "delegation": "inline", "stage": stage, "work_index": 0,
                "work_items": [{"id": "W1", "title": "one"}], "completed_work_items": ["W1"],
                "history": [history for history, _ in rows], "accepted": {history["action"]: r for history, r in rows}}

    def test_every_step_of_an_inline_item_is_listed_where_the_item_is_reconciled(self) -> None:
        import shiploop_planning_revision as planning_revision
        state = self.two_step_item("system-test-author")
        lines = [line for line in navigator._builds_on_lines(self.root, state, "system-test-author", None)
                 if line.startswith("- W1")]
        self.assertEqual(lines, ["- W1 step-plan result: RUN/results/sp.md", "- W1 test-spec result: RUN/results/ts.md",
                                 "- W1 test S1 result: RUN/results/te1.md", "- W1 test S2 result: RUN/results/te2.md"])
        state = self.two_step_item("reflect-and-revise")
        lines = [line for line in navigator._builds_on_lines(self.root, state, "reflect-and-revise", "W1")
                 if line.startswith("- W1")]
        for label, action in (("test S1", "te1"), ("test S2", "te2"), ("document S1", "dc1"), ("document S2", "dc2")):
            self.assertIn("- W1 " + label + " result: RUN/results/" + action + ".md", lines)
        self.assertEqual([planning_revision.step_actions(state, "W1", stage) for stage in ("implement", "test", "document")],
                         [["im1", "im2"], ["te1", "te2"], ["dc1", "dc2"]])

    def test_a_send_back_keeps_the_done_steps_and_a_plan_without_marks_starts_the_aggregate_again(self) -> None:
        # Fix forward: the two documented steps stay done across the send-back (planning_revision._StepLists), with
        # done_steps naming how many the next plan must keep; a step plan that marks none starts the aggregate again.
        import shiploop_planning_revision as planning_revision
        state = self.two_step_item("step-plan", row("dc3", "document", "W1", {}, outcome="send-back"))
        self.assertEqual(planning_revision.step_actions(state, "W1", "test"), ["te1", "te2"])
        self.assertEqual(planning_revision.done_steps(state, "W1"), 2)
        state = self.two_step_item("test", row("sp2", "step-plan", "W1", {"steps": [{"id": "S1"}]}),
                                   row("im3", "implement", "W1", {}), row("te3", "test", "W1", {}))
        self.assertEqual(planning_revision.step_actions(state, "W1", "test"), ["te3"])
        self.assertEqual(planning_revision.step_actions(state, "W2", "test"), [])


# The focused command of the 2026-10-30 run's first step plan, as recorded (its late send-back cost 16 minutes of replay).
P0_SEARCH = ("rg -F -n '/** Parse a string into records; throws TypeError or line-numbered SyntaxError. */' src/records.js "
             "&& rg -F -n '/** Select matching records in input order; throws TypeError for non-arrays. */' src/records.js")


def stage_spec_duty(stage: str) -> str:
    import shiploop_prompts as prompts
    return prompts.prompt(stage)


# The narrative's title quotes the request's first words; outside the inner loop (whose dry-run work item is the request)
# the tail is only in a quote of the whole request.
DRY_RUN_REQUEST = ("Fix the page count. Keep the API exactly as it is for every existing caller of the module, and add one "
                   "regression test that fails before the fix.")


def dry_run_packets(stop_at: str | None = None):
    """(state, the producer packet's file text) for each producer action of the dry-run delivery walk, and the state an
    Improve child parks after it as ``(waiting, None)``.  With ``stop_at``, the one item is ``(the state at that stage's
    first produce, None)``."""
    import shiploop_navigator_dry_run as dry_run
    state = navigator.new_state("/simulation-only/repo", DRY_RUN_REQUEST, delegation="inline")
    with tempfile.TemporaryDirectory(prefix="shiploop-handoff-dry-") as temp:
        for step in dry_run.activity():
            action = navigator.current_action(state)["id"]
            if step["command"] != "produce":
                state = navigator.finish_improve(state, action, step["receipt"], step.get("final_result"))
                continue
            if stop_at is not None:
                if navigator.current_stage(state) == stop_at:
                    yield state, None
                    return
            else:
                yield state, navigator.render(None, Path(temp), state)
            state = navigator.apply(state, action, step["result"])
            if state.get("active_improve") is not None and stop_at is None:
                yield state, None
    if stop_at is not None:
        raise AssertionError("stage not reached: " + stop_at)


class RequestAndReviewedInputTests(unittest.TestCase):
    """Owner decision D2 (2026-10-17): the request is quoted whole at intake, spec and plan, and named by its file in every
    other packet (finding A AX-3: 125 KB across 25 producer packets and 51 KB across 11 handoffs).  Unit U2: the Improve
    handoff names the producer's packet and result instead of quoting their sources again (B BX-3, C X5/C2-16, F F-2)."""

    def test_the_request_is_quoted_whole_only_at_intake_spec_and_plan(self) -> None:
        seen = set()
        for state, packet in dry_run_packets():
            if packet is None:
                continue
            stage = navigator.current_stage(state)
            seen.add(stage)
            with self.subTest(stage=stage):
                whole = stage in ("intake", "spec", "plan")
                self.assertEqual("----- BEGIN ORIGINAL REQUEST " in packet, whole)
                self.assertEqual("Only the END marker carrying tag" in packet, whole)
                if stage not in stage_spec.INNER:                          # an inner packet's work item is the request here
                    self.assertEqual("one regression test that fails before the fix" in packet, whole)
                self.assertEqual(packet.splitlines().count(navigator.REQUEST_POINTER), 0 if whole else 1)
                self.assertEqual("Sentence index of this request" in packet, stage == "intake")
        self.assertTrue({"intake", "discovery", "spec", "plan", "step-plan", "implement", "release-verify"} <= seen, seen)

    def test_every_handoff_names_the_producer_packet_and_result_and_quotes_no_knowledge_file(self) -> None:
        seen = []
        for state, packet in dry_run_packets():
            if packet is not None:
                continue
            child = state["active_improve"]
            handoff = navigator.improve_handoff_text(None, Path("/simulation-only/run"), state)
            with self.subTest(stage=child["stage"]):
                seen.append(child["stage"])
                self.assertIn("What the reviewed stage read and was handed (untrusted host records; open the parts its "
                              "result cites): its packet RUN/packets/" + child["action_id"] + ".md and its result RUN/inbox/"
                              + child["action_id"] + ".md.", handoff)
                self.assertNotIn(navigator.READS_HEAD, handoff)
                self.assertNotIn(navigator.HANDOFF_HEAD, handoff)
                self.assertEqual("----- BEGIN ORIGINAL REQUEST " in handoff, child["stage"] in ("spec", "plan"))
                self.assertNotIn("Revisit: ", handoff)                     # a first visit
        self.assertTrue({"spec", "plan", "step-plan", "document", "reflect-and-revise"} <= set(seen), seen)
        self.assertNotIn("implement", seen)                                # the step's review follows document (T §8)
        self.assertNotIn("test-spec", seen)                                # no Improve stage since 2026-10-26

    def test_a_revisited_stages_handoff_names_the_previous_accepted_result_and_the_send_back_result(self) -> None:
        state, _ = next(dry_run_packets(stop_at="implement"))
        send_back = navigator.current_action(state)["id"]
        state = navigator.apply(state, send_back, {"outcome": "send-back", "summary": "Criterion unachievable as planned."})
        self.assertEqual(navigator.current_stage(state), "step-plan")
        previous = navigator._sent_back_results(state, "step-plan", "W1")[1]
        waiting = navigator.apply(state, navigator.current_action(state)["id"], {"outcome": "done", "summary": "Amended."})
        self.assertEqual(waiting["active_improve"]["stage"], "step-plan")
        lines = navigator._reviewed_input_lines(Path("/r"), waiting, "step-plan", "W1")
        self.assertEqual(lines[-1], "Revisit: W1 is back at step-plan (send-back 1); the "
                                    "previous accepted step-plan result: RUN/results/" + previous + ".md; the send-back result "
                                    "that sent it back: RUN/results/" + send_back + ".md.")
        self.assertIn(lines[-1], navigator.improve_handoff_text(None, Path("/r"), waiting))


class RequestIndexTests(unittest.TestCase):
    """RUN/request.md: the request verbatim and its sentence index S1..Sn.  Intake's summary must cite every sentence
    (IN1, 2026-10-26: it was a counted notice that never refused)."""

    import shiploop_request as request  # noqa: E402

    PROMPT = ("In this project, paginate() loses the last page. It should return { page: 3 }!\n\n"
              "Requirements:\n1. Add a regression test.\n2. Keep the API, e.g. the signature, unchanged?\n"
              "- Do not touch docs.")

    def test_the_sentence_ids_equal_the_split_of_the_stored_request(self) -> None:
        sentences = self.request.sentences(self.PROMPT)
        self.assertEqual(sentences, ["In this project, paginate() loses the last page.", "It should return { page: 3 }!",
                                     "Requirements:", "1. Add a regression test.",
                                     "2. Keep the API, e.g. the signature, unchanged?", "- Do not touch docs."])
        self.assertEqual("".join(sentences).replace(" ", ""), "".join(self.PROMPT.split()))   # lossless
        text = self.request.render(self.PROMPT)
        self.assertEqual(self.request.index(text), sentences)
        self.assertIn("\n~~~text\n" + self.PROMPT + "\n~~~\n", text)                           # verbatim
        self.assertIn("- S6: - Do not touch docs.", text)
        fenced = self.request.render("Keep ~~~ fences.")
        self.assertIn("\n~~~~text\nKeep ~~~ fences.\n~~~~\n", fenced)

    def test_the_refusal_names_each_uncited_sentence_and_ranges_count(self) -> None:
        cited = {"outcome": "done", "summary": "S1 maps to R-1; S2-S4 to the test; S5 to S6 are kept."}
        self.request.check(self.PROMPT, "intake", cited)
        with self.assertRaises(self.request.RequestError) as caught:
            self.request.check(self.PROMPT, "intake", dict(cited, summary="S1 is the bug; S3..S4 the test."))
        self.assertTrue(str(caught.exception).startswith("intake's summary cites no S2, S5, S6 of the request's "
                                                         "sentences S1..S6 (RUN/request.md)"), str(caught.exception))
        # The repair names ranges and forbids copying: 2 of 3 long-request repairs pasted the whole request
        # (stage-prompt review, 2026-10-31).
        self.assertIn("(S<n>, or a range S<a>-S<b> that holds it; do not copy the sentences)", str(caught.exception))
        self.request.check(self.PROMPT, "intake", {"outcome": "blocked", "summary": "S1"})   # only a done intake
        self.request.check(self.PROMPT, "intake", {"outcome": "done"})   # no summary: the shape's refusal names it
        self.request.check(self.PROMPT, "spec", dict(cited, summary="R-1"))               # only intake

    def test_init_writes_the_file_intake_points_at_it_and_complete_refuses_an_uncited_sentence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            repo, run = base / "repo", base / "run"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
            env = {**os.environ, "SHIPLOOP_PROGRESS": "off", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
            started = subprocess.run([sys.executable, "-B", str(CLI), "init", "--repo", str(repo), "--prompt",
                                      self.PROMPT, "--run-dir", str(run)], env=env, text=True, capture_output=True,
                                     timeout=120)
            self.assertEqual(started.returncode, 0, started.stdout + started.stderr)
            text = (run / self.request.REQUEST_FILE).read_text(encoding="utf-8")
            self.assertEqual(self.request.index(text), self.request.sentences(self.PROMPT))
            state = store.read_record(run / "state.md")
            action = navigator.current_action(state)["id"]
            self.assertEqual(navigator.current_stage(state), "intake")
            packet = (run / "packets" / (action + ".md")).read_text(encoding="utf-8")
            self.assertIn(self.request.POINTER, packet)
            result = run / "inbox" / (action + ".md")
            result.write_text('```shiploop-state\n{"outcome": "done", "summary": "S1 is the bug; S3..S4 the test.", '
                              '"evidence_refs": []}\n```\n', encoding="utf-8")
            command = [sys.executable, "-B", str(CLI), "complete", "--run-dir", str(run), "--action", action,
                       "--result", str(result)]
            for verb in ("check", "complete"):   # the check and complete refuse the same uncited sentence
                with self.subTest(verb=verb):
                    done = subprocess.run([*command[:3], verb, *command[4:]], env=env, text=True, capture_output=True,
                                          timeout=120)
                    self.assertNotEqual(done.returncode, 0, done.stdout + done.stderr)
                    self.assertIn("intake's summary cites no S2, S5, S6 ", done.stdout + done.stderr)
            self.assertNotIn(action, store.read_record(run / "state.md")["accepted"])   # refused, not accepted
            result.write_text('```shiploop-state\n{"outcome": "done", "summary": "S1 is the bug; S2 its symptom; '
                              'S3..S4 the test; S5 a boundary; S6 a boundary.", "evidence_refs": []}\n```\n',
                              encoding="utf-8")
            done = subprocess.run(command, env=env, text=True, capture_output=True, timeout=120, check=False)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            later = store.read_record(run / "state.md")
            self.assertIn(action, later["accepted"])
            later_packet = navigator.packet_path(run, later).read_text(encoding="utf-8")
            self.assertNotIn(self.request.POINTER, later_packet)                         # intake only


class ConcernHandoffTests(RepoCase):
    @staticmethod
    def concern(ident: str, owner: str, decision: str) -> dict:
        return {"id": ident, "applies": "yes", "decision": decision, "anchor": "R-7", "owner_stage": owner}

    def lines(self, state: dict, stage: str) -> str:
        return "\n".join(navigator.handoff_lines(self.root, state, stage))

    def test_each_owner_gets_only_its_decisions_and_inner_owners_get_only_the_current_item(self) -> None:
        owned = (("test", "security", "Check the reader's access"),
                 ("document", "api", "Describe the new export contract"),
                 ("system-test-author", "messaging", "Observe queue delivery"),
                 ("release-plan", "state", "Check the release migration"),
                 ("operations", "config", "Verify the running settings"))
        plan = {"W1": [self.concern(ident, stage, decision) for stage, ident, decision in owned],
                "W2": [self.concern("api", "test", "Check the second item only"),
                       self.concern("ui", "document", "Document the second item only")]}
        plan["W1"].append(self.concern("ui", "step-plan", "Map the labels to a step"))
        results = [row("plan-1", "plan", None, {"concerns": plan})]
        for stage, ident, decision in owned:
            with self.subTest(stage=stage):
                state = item_state(self.repo, "W1", results, stage)
                packet = self.lines(state, stage)
                self.assertIn(f"Applicable plan concerns for W1 assigned to {stage}", packet)
                self.assertIn(f"- {ident} (owner: {stage}; anchor: R-7): {decision}", packet)
                for other in [*(d for s, _, d in owned if s != stage), "second item only", "Map the labels"]:
                    self.assertNotIn(other, packet)
                if stage in ("test", "document"):
                    second = self.lines(item_state(self.repo, "W2", results, stage), stage)
                    self.assertIn(f"Applicable plan concerns for W2 assigned to {stage}", second)
                    self.assertIn("second item only", second)
                    self.assertNotIn(decision, second)
        for follow_stage in ("release-check", "release", "release-verify"):
            with self.subTest(follow_stage=follow_stage):
                packet = self.lines(item_state(self.repo, "W1", results, follow_stage), follow_stage)
                self.assertIn("Plan release decisions for W1 (current plan; owned by release-plan):", packet)
                self.assertIn("- state (owner: release-plan; anchor: R-7): Check the release migration", packet)
                for other in ("Check the reader's access", "Describe the new export contract", "Observe queue delivery",
                              "Verify the running settings", "second item only", "Map the labels"):
                    self.assertNotIn(other, packet)
        for stage in ("step-plan", "test-spec", "system-test", "handoff"):
            self.assertNotIn("Applicable plan concerns", self.lines(state, stage))
            self.assertNotIn("Plan release decisions", self.lines(state, stage))

    def test_only_current_plan_and_queue_supply_rows_including_after_add_work(self) -> None:
        old = {"W1": [self.concern("security", "system-test-author", "superseded access decision")]}
        current = {"W1": [self.concern("security", "system-test-author", "current access decision")],
                   "W2": [{"id": "security", "applies": "no", "reason": "old inapplicability reasoning"}],
                   "W3": [self.concern("security", "system-test-author", "decision for removed item")]}
        results = [row("plan-0", "plan", None, {"concerns": old}),
                   row("plan-1", "plan", None, {"concerns": current}),
                   row("add", "product-acceptance", None, {"work_items": [{"id": "W4", "title": "Late work"}]},
                       outcome="add-work")]
        state = item_state(self.repo, "W1", results, "system-test-author")
        state["work_items"].append({"id": "W4", "title": "Late work"})
        packet = self.lines(state, "system-test-author")
        self.assertIn("current access decision", packet)
        for omitted in ("superseded", "old inapplicability", "decision for removed", "plan concerns for W2",
                        "plan concerns for W4"):
            self.assertNotIn(omitted, packet)

        state["history"].append({"action": "reconcile", "stage": "spec", "workitem": None, "outcome": "reconcile"})
        state["accepted"]["reconcile"] = {"outcome": "reconcile", "reconciliation_target": "spec"}
        self.assertNotIn("Applicable plan concerns", self.lines(state, "system-test-author"))

    def test_emitted_owner_and_acceptance_packets_keep_distinct_complete_spills(self) -> None:
        security = "Keep private exports scoped to their owners. " + "Security detail. " * 90
        diagnostics = "Observe export diagnostics. " + "Diagnostic detail. " * 90
        plan = inner.no_concerns_map(("W1", "W2"))
        for item, rows in {
            "W1": [self.concern("security", "system-test-author", security.strip()),
                   self.concern("observability", "system-test-author", diagnostics.strip())],
            "W2": [self.concern("security", "release-plan", "Verify release access before promotion")],
        }.items():
            replacements = {row["id"]: row for row in rows}
            plan[item] = [replacements.get(row["id"], row) for row in plan[item]]
        found = {}
        for key, state in plans.full_walk(plans.CASE, "inline", str(self.repo), self.root):
            stage = plans.stage_of(key)
            if stage not in ("system-test-author", "product-acceptance"):
                continue
            action = next(entry["action"] for entry in state["history"] if entry["stage"] == "plan")
            state["accepted"][action]["concerns"] = plan
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                packet = navigator.emit(None, self.root, state)
            pointer = f"fields/{action}-{stage}-W1-concerns-handoff.md"
            self.assertIn("RUN/" + pointer, packet)
            self.assertIn("Full packet: ", stdout.getvalue())
            self.assertIn("- security (owner: system-test-author; anchor: R-7): ", packet)
            spill = self.root / pointer
            content = spill.read_text(encoding="utf-8")
            self.assertIn(security.strip(), content)
            found[stage] = spill, content
            if stage == "product-acceptance":
                self.assertIn("Plan security decisions for W1 (current plan; owners retained):", packet)
                self.assertIn("- security (owner: release-plan; anchor: R-7): Verify release access", packet)
                self.assertNotIn("assigned to product-acceptance", packet)
                self.assertNotIn("Observe export diagnostics", packet + content)
                break
            self.assertIn(diagnostics.strip(), content)
        self.assertEqual(set(found), {"system-test-author", "product-acceptance"})
        self.assertNotEqual(found["system-test-author"][0], found["product-acceptance"][0])
        for spill, content in found.values():
            self.assertEqual(spill.read_text(encoding="utf-8"), content)

    def test_emitted_cd_follow_stages_keep_distinct_release_plan_concern_spills(self) -> None:
        migration = "Expand column before deploy, backfill in batches, contract after verify. " + "Migration step. " * 60
        switchover = "Promote dev -> staging -> prod with separate prod approval. " + "Switchover detail. " * 60
        plan = inner.no_concerns_map(("W1",))
        replacements = {
            "migrate-before": self.concern("migrate-before", "release-plan", migration.strip()),
            "switchover": self.concern("switchover", "release-plan", switchover.strip()),
            "security": self.concern("security", "system-test-author", "Keep private exports scoped"),
        }
        plan["W1"] = [replacements.get(row["id"], row) for row in plan["W1"]]
        found = {}
        cd_stages = ("release-plan", "release-check", "release", "release-verify")
        for key, state in plans.full_walk(plans.CASE, "inline", str(self.repo), self.root):
            stage = plans.stage_of(key)
            if stage not in cd_stages:
                continue
            action = next(entry["action"] for entry in state["history"] if entry["stage"] == "plan")
            state["accepted"][action]["concerns"] = plan
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                packet = navigator.emit(None, self.root, state)
            pointer = f"fields/{action}-{stage}-W1-concerns-handoff.md"
            self.assertIn("RUN/" + pointer, packet)
            self.assertIn("- migrate-before (owner: release-plan; anchor: R-7): ", packet)
            spill = self.root / pointer
            content = spill.read_text(encoding="utf-8")
            self.assertIn(migration.strip(), content)
            self.assertIn(switchover.strip(), content)
            self.assertNotIn("Keep private exports scoped", packet + content)
            if stage == "release-plan":
                self.assertIn("Applicable plan concerns for W1 assigned to release-plan (current plan):", packet)
            else:
                self.assertIn("Plan release decisions for W1 (current plan; owned by release-plan):", packet)
            found[stage] = spill, content
        self.assertEqual(set(found), set(cd_stages))
        self.assertEqual(len({spill for spill, _ in found.values()}), len(cd_stages))


class CaseSpecDeltaHandoffTests(RepoCase):
    """Follow-on Case Spec delta gating, v1 snapshot compatibility, and anti-reimplementation checks."""

    def test_v1_starting_knowledge_snapshot_still_decodes_cleanly(self) -> None:
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n### R-1: Initial\n- Base.\n\n## Retired\nnone\n",
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "v1 baseline")
        self.write_baseline()  # writes version: 1 snapshot

        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n### R-1: Initial\n- Base.\n\n### R-2: Added\n- New.\n\n## Retired\nnone\n",
        )
        diff = knowledge.spec_diff(self.root, self.state)
        self.assertIsNotNone(diff)
        self.assertIn("### R-2: Added", diff or "")

        delta = knowledge.case_delta(self.root, dict(self.state, case_id="C-2"))
        self.assertIsNotNone(delta)
        assert delta is not None
        self.assertEqual(delta.added_requirements, ("R-2",))
        self.assertEqual(delta.unchanged_requirements, ("R-1",))
        self.assertFalse(delta.environment_changed)

    def test_follow_on_gates_block_unchanged_reimplementation_and_require_delta_coverage(self) -> None:
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n"
            "### R-1: Settings Surface\n- Old settings layout.\n\n"
            "### R-2: Core Chat\n- Existing chat loop.\n\n"
            "### R-4: Old Toggle\n- Legacy toggle.\n\n"
            "## Retired\nnone\n",
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "baseline spec")
        knowledge.record_baseline(self.root, self.state)

        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n"
            "### R-1: Settings Surface\n- Split Admin Settings from User Preferences.\n\n"
            "### R-2: Core Chat\n- Existing chat loop.\n\n"
            "### R-3: Guided Setup\n- Day-0 onboarding wizard.\n\n"
            "## Retired\n\n"
            "### R-4: Old Toggle\n- Retired toggle.\n",
        )
        state = dict(self.state, case_id="C-2")

        # spec.primary on follow-on refuses targeting only unchanged master R-2 when active delta exists.
        with self.assertRaises(ValueError) as spec_err:
            primary.check_spec(self.repo, "spec", {"outcome": "done", "primary": ["R-2"]}, root=self.root, state=state)
        self.assertIn("unchanged master requirement(s)", str(spec_err.exception))

        # Targeting the active delta requirements passes.
        primary.check_spec(self.repo, "spec", {"outcome": "done", "primary": ["R-1", "R-3"]}, root=self.root, state=state)

        # plan work_items omitting delta requirement R-3 or R-4 is refused.
        plan_state = dict(state, status="active", stage="plan")
        with self.assertRaises(ValueError) as missing_delta:
            primary.check_queue(
                plan_state,
                "plan",
                {"outcome": "done", "work_items": [{"id": "W1", "title": "Update settings", "follows": ["R-1"]}]},
                root=self.root,
            )
        self.assertIn("changed/added/retired R-3, R-4", str(missing_delta.exception))

        # Reimplementation work item following only unchanged master R-2 (without regression/repair framing) is refused.
        with self.assertRaises(ValueError) as reimpl_err:
            primary.check_queue(
                plan_state,
                "plan",
                {
                    "outcome": "done",
                    "work_items": [
                        {"id": "W1", "title": "Deliver C-2 delta", "follows": ["R-1", "R-3", "R-4"]},
                        {"id": "W2", "title": "Build Core Chat", "follows": ["R-2"]},
                    ],
                },
                root=self.root,
            )
        self.assertIn("follows only unchanged master requirement(s)", str(reimpl_err.exception))

        # Explicitly framed baseline regression/repair work item IS allowed alongside delta items.
        primary.check_queue(
            plan_state,
            "plan",
            {
                "outcome": "done",
                "work_items": [
                    {"id": "W1", "title": "Deliver C-2 delta", "follows": ["R-1", "R-3", "R-4"]},
                    {"id": "W2", "title": "Repair R-2 regression bug", "follows": ["R-2"]},
                ],
            },
            root=self.root,
        )

        # Case-delta packet block surfaces exact IDs and unchanged do-not-reimplement list.
        delta_lines = "\n".join(primary.case_delta_lines(self.root, plan_state, "plan"))
        self.assertIn("Case C-2 incremental spec (RUN/case-spec.md; master spec KNOWLEDGE/spec.md):", delta_lines)
        self.assertIn("- Added (implement): R-3", delta_lines)
        self.assertIn("- Modified (implement delta lines only; preserve existing behaviour): R-1", delta_lines)
        self.assertIn("- Retired (remove/deprecate): R-4", delta_lines)
        self.assertIn("- Unchanged master (preserve & regression-check only; DO NOT reimplement): R-2", delta_lines)

        # Adding/modifying an AD-<n> allows a work item following only unchanged master R-2 alongside that AD-<n>.
        self.home(
            "architecture.md",
            "# Architecture\n\n## Decisions\n\n### AD-2: Async Queue\n- Move R-2 delivery to worker.\n\n## Superseded\nnone\n",
        )
        primary.check_queue(
            plan_state,
            "plan",
            {
                "outcome": "done",
                "work_items": [
                    {"id": "W1", "title": "Deliver C-2 delta", "follows": ["R-1", "R-3", "R-4"]},
                    {"id": "W2", "title": "Wire worker for AD-2", "follows": ["R-2", "AD-2"]},
                ],
            },
            root=self.root,
        )

        # _followed_lines highlights modified R-1 delta lines while leaving unchanged R-2 without a delta banner.
        followed = "\n".join(
            navigator._followed_lines(
                self.repo,
                "Followed",
                [("R-1", ""), ("R-2", "")],
                root=self.root,
                state=plan_state,
            )
        )
        self.assertIn(
            "- R-1 [modified in C-2 — implement delta below; preserve untouched master clauses in KNOWLEDGE/spec.md]:",
            followed,
        )
        self.assertIn("  - [-] - Old settings layout.", followed)
        self.assertIn("  - [+] - Split Admin Settings from User Preferences.", followed)
        self.assertNotIn("R-2 [modified in C-2", followed)

    def test_follow_on_without_requirement_delta_allows_maintenance_work_items(self) -> None:
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n### R-1: Core Chat\n- Existing chat loop.\n\n## Retired\nnone\n",
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "stable master spec")
        knowledge.record_baseline(self.root, self.state)

        plan_state = dict(self.state, case_id="C-2", status="active", stage="plan")
        primary.check_queue(
            plan_state,
            "plan",
            {
                "outcome": "done",
                "work_items": [
                    {"id": "W1", "title": "Tighten connection retry logging", "follows": ["R-1"]},
                ],
            },
            root=self.root,
        )

    def test_follow_on_exploration_banner_and_wide_stage_and_improve_routing(self) -> None:
        # Greenfield (no master spec.md at init): exploration stages and Improve handoff emit no case-delta block.
        knowledge.record_baseline(self.root, self.state)
        for stage in primary.EXPLORATION_DELTA_STAGES:
            self.assertEqual(primary.case_delta_lines(self.root, dict(self.state, status="active"), stage), [])
        self.assertEqual(primary.case_delta_lines(self.root, dict(self.state, status="active"), "plan", for_improve=True), [])

        # Follow-on baseline (master R-1, R-2, AD-1, environment.md committed at init).
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n"
            "### R-1: Core Chat\n- Existing chat loop.\n\n"
            "### R-2: Auth\n- Existing login.\n\n"
            "## Retired\nnone\n",
        )
        self.home(
            "architecture.md",
            "# Architecture\n\n## Decisions\n\n### AD-1: Store\n- SQLite.\n\n## Superseded\nnone\n",
        )
        self.home("environment.md", "# Env\n\n## Commands\n- `pytest`\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "master baseline")
        (self.root / knowledge.RUN_STARTING_KNOWLEDGE).unlink()
        (self.root / knowledge.RUN_BASELINE).unlink()
        knowledge.record_baseline(self.root, self.state)

        follow_state = dict(self.state, case_id="C-2", status="active")
        for stage in primary.EXPLORATION_DELTA_STAGES:
            with self.subTest(exploration_stage=stage):
                banner = "\n".join(primary.case_delta_lines(self.root, follow_state, stage))
                self.assertIn("Follow-on Case C-2 (existing master knowledge; RUN/case-spec.md):", banner)
                self.assertIn("KNOWLEDGE/spec.md (R-1, R-2)", banner)
                self.assertIn("KNOWLEDGE/architecture.md (AD-1)", banner)
                self.assertIn("KNOWLEDGE/environment.md (present)", banner)
                self.assertIn("Leverage existing specs, architecture, and environment", banner)

        # Add R-3, AD-2, and update environment.md; verify execution stages and Improve handoff surface all deltas.
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n"
            "### R-1: Core Chat\n- Existing chat loop.\n\n"
            "### R-2: Auth\n- Existing login.\n\n"
            "### R-3: Export\n- CSV export.\n\n"
            "## Retired\nnone\n",
        )
        self.home(
            "architecture.md",
            "# Architecture\n\n## Decisions\n\n### AD-1: Store\n- SQLite.\n\n"
            "### AD-2: CSV Formatter\n- Streaming CSV.\n\n## Superseded\nnone\n",
        )
        self.home("environment.md", "# Env\n\n## Commands\n- `pytest`\n- `ruff check`\n")

        import shiploop_standalone_improve as standalone_improve
        selected = standalone_improve.resolve_skill(str(CARD))
        walked_plan = None
        for key, walked in plans.full_walk(plans.CASE, "inline", str(self.repo), self.root):
            if plans.stage_of(key) == "plan":
                walked_plan = walked
                break
        assert walked_plan is not None
        spec_action = next(row["action"] for row in walked_plan["history"] if row["stage"] == "spec")
        walked_plan = dict(walked_plan, case_id="C-2")
        walked_plan["accepted"] = dict(
            walked_plan["accepted"],
            **{spec_action: {**walked_plan["accepted"][spec_action], "primary": ["R-3"]}},
        )

        for stage in ("test-spec", "implement", "test", "document", "system-test-author", "system-test", "release-plan", "release-verify"):
            with self.subTest(execution_stage=stage):
                lines = "\n".join(primary.case_delta_lines(self.root, dict(walked_plan, stage=stage), stage))
                self.assertIn("- Added (implement): R-3", lines)
                self.assertIn("- Unchanged master (preserve & regression-check only; DO NOT reimplement): R-1, R-2", lines)
                self.assertIn("- Architecture/Environment delta: AD-2 (added); environment.md updated", lines)

        waiting = navigator.apply(walked_plan, navigator.current_action(walked_plan)["id"],
                                  {"outcome": "done", "summary": "plan", "work_items": [{"id": "W1", "title": "Export", "follows": ["R-3"]}]})
        bound = dict(waiting, active_improve=standalone_improve.binding(
            waiting, waiting["active_improve"]["action_id"], "plan",
            waiting["active_improve"]["seed_result"], selected,
            improve_action=waiting["active_improve"]["improve_action"]))
        handoff = navigator.improve_handoff_text(None, self.root, bound)
        self.assertIn("- Added (implement): R-3", handoff)
        self.assertIn("- Architecture/Environment delta: AD-2 (added); environment.md updated", handoff)
        commit_cmd_pos = handoff.find("improve-commit")
        self.assertNotEqual(commit_cmd_pos, -1)
        self.assertLess(commit_cmd_pos, 4500)

        # Master baseline excludes mid-run added R-3 / AD-2 and compacts 3+ preserve_only IDs with _id_ranges.
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n"
            "### R-1: Core Chat\n- Existing chat loop.\n\n"
            "### R-2: Auth\n- Existing login.\n\n"
            "### R-3: Audit\n- Existing audit.\n\n"
            "### R-4: Export\n- CSV export.\n\n"
            "## Retired\nnone\n",
        )
        # Re-seed baseline with R-1..R-3 so R-4 is added mid-run while R-1..R-3 are preserve_only.
        (self.repo / "docs/shiploop/spec.md").write_text(
            "# Spec\n\n## Requirements\n\n"
            "### R-1: Core Chat\n- Existing chat loop.\n\n"
            "### R-2: Auth\n- Existing login.\n\n"
            "### R-3: Audit\n- Existing audit.\n\n"
            "## Retired\nnone\n",
            encoding="utf-8",
        )
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "three master reqs")
        (self.root / knowledge.RUN_STARTING_KNOWLEDGE).unlink()
        (self.root / knowledge.RUN_BASELINE).unlink()
        knowledge.record_baseline(self.root, self.state)
        (self.repo / "docs/shiploop/spec.md").write_text(
            (self.repo / "docs/shiploop/spec.md").read_text(encoding="utf-8").replace(
                "## Retired", "### R-4: Export\n- CSV.\n\n## Retired"
            ),
            encoding="utf-8",
        )
        (self.repo / "docs/shiploop/architecture.md").write_text(
            (self.repo / "docs/shiploop/architecture.md").read_text(encoding="utf-8").replace(
                "## Superseded", "### AD-3: Export Adapter\n- Adapter.\n\n## Superseded"
            ),
            encoding="utf-8",
        )
        walked_plan["accepted"][spec_action]["primary"] = ["R-4"]
        expl_banner = "\n".join(primary.case_delta_lines(self.root, dict(walked_plan, status="active", active_improve=None), "spec"))
        self.assertIn("KNOWLEDGE/spec.md (R-1, R-2, R-3)", expl_banner)
        self.assertNotIn("R-4", expl_banner)
        self.assertNotIn("AD-3", expl_banner)
        exec_banner = "\n".join(primary.case_delta_lines(self.root, dict(walked_plan, status="active", active_improve=None), "plan"))
        self.assertIn("- Unchanged master (preserve & regression-check only; DO NOT reimplement): R-1..R-3", exec_banner)

    def test_follow_on_pending_primary_and_step_plan_follows_guard(self) -> None:
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n"
            "### R-1: Core Chat\n- Existing chat.\n\n"
            "### R-2: Pending Export\n- Pending export.\n\n"
            "## Retired\nnone\n",
        )
        self.home(
            "architecture.md",
            "# Architecture\n\n## Decisions\n\n### AD-1: Store\n- SQLite.\n\n## Superseded\nnone\n",
        )
        self.home("environment.md", "# Env\n\n## Commands\n- `pytest`\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "baseline")
        knowledge.record_baseline(self.root, self.state)

        state = navigator.new_state(str(self.repo), "Implement pending R-2.")
        for _ in range(3):
            state = navigator.apply(state, navigator.current_action(state)["id"], {"outcome": "done", "summary": "ok"})
        spec_action = navigator.current_action(state)["id"]
        state = navigator.apply(state, spec_action, {"outcome": "done", "summary": "spec", "primary": ["R-2"]})
        # Even while spec is parked in active_improve (before finish_improve), primary_ids() and case_delta_lines()
        # recognize pending R-2 as Active primary rather than DO NOT reimplement.
        spec_improve_lines = "\n".join(primary.case_delta_lines(self.root, dict(state, case_id="C-2"), "spec", for_improve=True))
        self.assertIn("- Active primary (spec unchanged since init; implement/verify per request): R-2", spec_improve_lines)
        self.assertIn("- Unchanged master (preserve & regression-check only; DO NOT reimplement): R-1", spec_improve_lines)
        state = navigator.finish_improve(state, spec_action, {"summary": "ok"})
        state = dict(state, case_id="C-2")

        # Pending-primary-only run (changed_reqs=[]) still refuses unframed reimplementation of R-1 in check_queue
        # and step-plan _handoff_fault, while allowing slice="corrective" and preservation/compat framing.
        with self.assertRaises(ValueError) as pending_reimpl:
            primary.check_queue(
                dict(state, status="active", stage="plan"),
                "plan",
                {
                    "outcome": "done",
                    "work_items": [
                        {"id": "W1", "title": "Implement R-2", "follows": ["R-2"]},
                        {"id": "W2", "title": "Rebuild chat", "follows": ["R-1"]},
                    ],
                },
                root=self.root,
            )
        self.assertIn("follows only unchanged master requirement(s) (R-1)", str(pending_reimpl.exception))
        primary.check_queue(
            dict(state, status="active", stage="plan"),
            "plan",
            {
                "outcome": "done",
                "work_items": [
                    {"id": "W1", "title": "Implement R-2", "follows": ["R-2"]},
                    {"id": "W2", "title": "Preserve chat API compatibility", "follows": ["R-1"]},
                ],
            },
            root=self.root,
        )
        pending_step = dict(state, stage="inner-loop", work_items=[{"id": "W1", "title": "Build chat", "context": "reimplement"}], work_index=0)
        self.assertIsNotNone(navigator._handoff_fault(self.root, pending_step, "step-plan", {"outcome": "done", "follows": ["R-1"], "summary": "chat"}, "complete"))

        # Unchanged primary R-2 appears as Active primary rather than DO NOT reimplement.
        plan_lines = "\n".join(primary.case_delta_lines(self.root, state, "plan"))
        self.assertIn("- Active primary (spec unchanged since init; implement/verify per request): R-2", plan_lines)
        self.assertIn("- Unchanged master (preserve & regression-check only; DO NOT reimplement): R-1", plan_lines)

        # Now add R-3; check_spec allows prompt-named pending R-2 alongside R-3, while refusing unmentioned R-1.
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n"
            "### R-1: Core Chat\n- Existing chat.\n\n"
            "### R-2: Pending Export\n- Pending export.\n\n"
            "### R-3: Audit\n- Audit trail.\n\n"
            "## Retired\nnone\n",
        )
        primary.check_spec(self.repo, "spec", {"outcome": "done", "primary": ["R-2", "R-3"]}, root=self.root, state=state)
        with self.assertRaises(ValueError) as unmentioned_err:
            primary.check_spec(self.repo, "spec", {"outcome": "done", "primary": ["R-1", "R-3"]}, root=self.root, state=state)
        self.assertIn("unchanged master requirement(s) R-1", str(unmentioned_err.exception))

        state["accepted"][spec_action]["primary"] = ["R-3"]
        step_state = dict(state, stage="inner-loop", work_items=[{"id": "W1", "title": "Build chat again", "context": "reimplement"}], work_index=0)
        fault = navigator._handoff_fault(self.root, step_state, "step-plan", {"outcome": "done", "follows": ["R-1"], "summary": "redoing chat"}, "complete")
        self.assertIsNotNone(fault)
        assert fault is not None
        self.assertIn("Scope follows in {result} to Case C-2", fault.fix)
        # Delta R-3 passes; regression/preservation-framed R-1 passes; corrective slice passes; AD-2-backed R-1 passes.
        self.assertIsNone(navigator._handoff_fault(self.root, step_state, "step-plan", {"outcome": "done", "follows": ["R-3"], "summary": "audit"}, "complete"))
        self.assertIsNone(navigator._handoff_fault(self.root, step_state, "step-plan", {"outcome": "done", "follows": ["R-1"], "summary": "regression check"}, "complete"))
        self.assertIsNone(navigator._handoff_fault(self.root, dict(step_state, work_items=[{"id": "W1", "title": "Repair", "slice": "corrective", "context": "fix"}]), "step-plan", {"outcome": "done", "follows": ["R-1"], "summary": "fix"}, "complete"))
        self.home(
            "architecture.md",
            "# Architecture\n\n## Decisions\n\n### AD-1: Store\n- SQLite.\n\n### AD-2: Adapter\n- Wrap R-1.\n\n## Superseded\nnone\n",
        )
        self.assertIsNone(navigator._handoff_fault(self.root, step_state, "step-plan", {"outcome": "done", "follows": ["R-1", "AD-2"], "summary": "wire"}, "complete"))
        # _followed_lines renders line-level delta for modified AD-<n>.
        self.home(
            "architecture.md",
            "# Architecture\n\n## Decisions\n\n### AD-1: Store\n- SQLite with WAL.\n\n## Superseded\nnone\n",
        )
        followed_arch = "\n".join(navigator._followed_lines(self.repo, "Followed", [("AD-1", "")], root=self.root, state=step_state))
        self.assertIn("- AD-1 [modified in C-2 — apply decision delta below; preserve unaffected architecture in KNOWLEDGE/architecture.md]:", followed_arch)
        self.assertIn("  - [-] - SQLite.", followed_arch)
        self.assertIn("  - [+] - SQLite with WAL.", followed_arch)

    def test_improve_commit_refreshes_case_spec_on_disk(self) -> None:
        from types import SimpleNamespace
        import shiploop_standalone_improve as standalone_improve

        self.home("spec.md", "# Spec\n\n## Requirements\n\n### R-1: Core\n- Base.\n\n## Retired\nnone\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "initial spec")
        state = navigator.new_state(str(self.repo), "Add R-2 export.")
        knowledge.record_baseline(self.root, state)
        for _ in range(3):
            state = navigator.apply(state, navigator.current_action(state)["id"], {"outcome": "done", "summary": "ok"})
        spec_action = navigator.current_action(state)["id"]
        state = navigator.apply(state, spec_action, {"outcome": "done", "summary": "spec", "primary": ["R-1"]})
        selected = standalone_improve.resolve_skill(str(CARD))
        state = dict(state, case_id="C-2", active_improve=standalone_improve.binding(
            state, spec_action, "spec", state["active_improve"]["seed_result"], selected,
            improve_action=state["active_improve"]["improve_action"]))
        navigator.save(self.root, state)

        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n### R-1: Core\n- Base.\n\n### R-2: Export\n- Added during review.\n\n## Retired\nnone\n",
        )
        msg_path = navigator.improve_commit_message_path(state["active_improve"])
        msg_path.parent.mkdir(parents=True, exist_ok=True)
        msg_path.write_text("docs(shiploop): refine spec\n\nKey learnings:\n- Added R-2 cleanly.\n", encoding="utf-8")
        core = SimpleNamespace(PACKAGE_ROOT=ROOT / "skills" / "shiploop", CLI_FILE=CLI)
        args = SimpleNamespace(action=state["active_improve"]["improve_action"], message=str(msg_path), remote_change=False)
        with mock.patch.object(navigator.improve_changes, "review_changes", return_value=([], ["docs/shiploop/spec.md"])):
            with contextlib.redirect_stdout(io.StringIO()):
                rc = navigator._improve_commit(core, self.root, state, args)
        self.assertEqual(rc, 0)
        case_text = (self.root / knowledge.CASE_SPEC_FILE).read_text(encoding="utf-8")
        self.assertIn("### R-2", case_text)
        self.assertIn("## Added Requirements (Implement)", case_text)

    def test_nfr_follows_packet_quoting_test_spec_and_follow_on_queue(self) -> None:
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n### R-1 Core\n- Base.\n\n"
            "## Non-functional requirements\n\n### NFR-1 Latency\n- Under 250ms.\n\n## Retired\nnone\n",
        )
        self.home("architecture.md", "# Architecture\n\n## Decisions\n\n### AD-1 Stack\n- Fast path.\n\n## Superseded\nnone\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "baseline with nfr")

        state = navigator.new_state(str(self.repo), "Tighten NFR-1 latencySLA.", delegation="inline",
                                    planning_review="none")
        knowledge.record_baseline(self.root, state)
        while navigator.current_stage(state) != "plan":
            st = navigator.current_stage(state)
            act = navigator.current_action(state)["id"]
            extra = {"primary": ["R-1"]} if st == "spec" else {}
            state = navigator.apply(state, act, {"outcome": "done", "summary": "ok", **extra})
            if state.get("active_improve") is not None:
                state = navigator.finish_improve(state, act, {"summary": "ok"})
        # Check prompt-named unchanged NFR-1 passes check_queue / _handoff_fault for follow-on work.
        plan_state = {**state, "case_id": "C-2", "stage": "plan", "action": {"id": "p1", "stage": "plan"}}
        primary.check_queue(
            plan_state,
            "plan",
            {"outcome": "done", "work_items": [
                {"id": "W0", "title": "Regression R-1", "follows": ["R-1"]},
                {"id": "W1", "title": "Tune latency", "follows": ["NFR-1", "AD-1"]},
            ]},
            root=self.root,
        )
        # Now modify NFR-1 while leaving R-1 unchanged; mixed ["R-1", "NFR-1"] must also pass.
        self.home(
            "spec.md",
            "# Spec\n\n## Requirements\n\n### R-1 Core\n- Base.\n\n"
            "## Non-functional requirements\n\n### NFR-1 Latency\n- Under 150ms.\n\n## Retired\nnone\n",
        )
        # Advance via real plan -> prepare -> step-plan -> test-spec and render real packet with NFR-1.
        state = navigator.apply(state, navigator.current_action(state)["id"], {
            "outcome": "done",
            "summary": "plan",
            "work_items": [{"id": "W1", "title": "Tune latency", "follows": ["R-1", "NFR-1", "AD-1"]}],
        })
        state = navigator.apply(state, navigator.current_action(state)["id"], {"outcome": "done", "summary": "prepare"})
        self.assertIsNone(navigator._handoff_fault(
            self.root, {**state, "case_id": "C-2"}, "step-plan",
            {"outcome": "done", "follows": ["R-1", "NFR-1"], "summary": "tune latency"},
            "complete",
        ))
        self.assertIsNone(navigator._handoff_fault(
            self.root, {**state, "case_id": "C-2"}, "step-plan",
            {"outcome": "done", "follows": ["NFR-1"], "summary": "tune latency"},
            "complete",
        ))
        state = navigator.apply(state, navigator.current_action(state)["id"], {
            "outcome": "done",
            "summary": "step-plan",
            "follows": ["R-1", "NFR-1", "AD-1"],
            "criteria": [{"id": "C1", "text": "Verify NFR-1 under 150ms", "confirm": "executed"}],
            "test_commands": [{"suite": "focused", "ids": ["T-NFR"], "criteria": ["C1"], "command": "true"}],
            "steps": [{"id": "S1", "task": "Tune NFR-1", "criteria": ["C1"], "proof": "true"}],
        })
        state = {**state, "case_id": "C-2"}
        followed = "\n".join(navigator._followed_lines(
            self.repo, "Followed", [("NFR-1", "")], root=self.root, state=state,
        ))
        self.assertIn("- NFR-1 [modified in C-2", followed)
        self.assertIn("  - [-] - Under 250ms.", followed)
        self.assertIn("  - [+] - Under 150ms.", followed)
        ts_pkt = navigator.render(None, self.root, state)
        self.assertIn("NFR-1 Latency", ts_pkt)
        self.assertIn("- NFR-1 [modified in C-2", ts_pkt)
        import shiploop_expectations as expectations
        self.assertIsNone(expectations.check_test_cases(self.root, state, {
            "test_cases": [{
                "id": "T-NFR",
                "criterion": "C1",
                "requirement": "NFR-1",
                "oracle": "p95 < 150ms",
                "red": "fails at 240ms",
                "green": "passes at 110ms",
            }],
        }))


if __name__ == "__main__":
    unittest.main()
