#!/usr/bin/env python3
"""No-model checks for test/shiploop_e2e/fidelity.py: the record-only `fidelity` block of metrics.json (SPEC 2026-10-09).

The replay tests read the compact extracts of saved runs under test/fixtures/fidelity (cut by its extract.py from the
run folders of 2026-10-05, 2026-10-07 and 2026-10-08) and two extracts of the 2026-10-06 verify records, never the machine's
run folders. Each events.jsonl keeps its selected events at their original line numbers, so `event 493` below is the 0-based line
index 493 of the saved stream (line 494 in an editor). The host-stream shapes are the harness's own (Claude tool_use and
tool_result blocks, and Codex through its translator). No test starts a host, a model or a
listener, signals a process, or reads the machine's process table.

What the extracts can and cannot show (their limits are the tests' limits). extract.py keeps every call whose command or paths
mention a run, workspace, Improve or Until Loop directory, a kill or git, or that writes in place or names a workspace file, and
leaves the rest blank; a call that writes an owned file through a path built in a variable set by an EARLIER call is not recognised
by the extractor (no saved run does it). Results are kept only for refused or failed ShipLoop calls, and a heredoc body over 600
characters is cut, which can lose a ShipLoop verb that only the body named (the Codex run has 9 of its 10 refusals). The figures of
the uncut runs are in the journal; a pin here is a pin on the extract.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "skills" / "shiploop" / "scripts"
sys.path.insert(0, str(ROOT / "test" / "shiploop_e2e"))
sys.path.insert(0, str(ENGINE))
import metrics  # noqa: E402
import shiploop_expectations  # noqa: E402
import shiploop_store as store  # noqa: E402

FIXTURES = ROOT / "test" / "fixtures" / "fidelity"
EXPORTER = ROOT / "skills" / "shiploop-run-review" / "scripts" / "export.py"

CLAUDE = ("r1-battleship-sonnet", "r2-battleship-sonnet", "r3-battleship-sonnet", "r1-checkers-sonnet", "r2-checkers-sonnet",
          "r3-checkers-sonnet", "v1230-battleship-sonnet")
SAVED = CLAUDE
V1220 = ("v1220-battleship-sonnet",)
CODEX = "v1210-battleship-luna-xhigh"


def fidelity_module():
    import fidelity
    return fidelity


def stage_table_dir(tmp: Path, planning_choice: bool = True, extra_run: str | None = None) -> Path:
    """A stand-in for <engine scripts>/shiploop_stage_spec.py built from the engine's table as test/fixtures/fidelity/extract.py
    froze it, so a later change to the engine's table cannot move a saved run's declared checks. Without
    PLANNING_CHOICE_STAGES it is the shape of the 1.21.0 table, which the exporter's stage_catalog cannot read."""
    table = json.loads((FIXTURES / "stage_table.json").read_text())
    rows = {name: {"goal": name, **row} for name, row in table["rows"].items()}
    if extra_run:  # a run the harness has no record kind for, declared by test-green
        rows["test-green"]["complete_runs"] = [*rows["test-green"]["complete_runs"], extra_run]
    source = ("from types import SimpleNamespace as N\n"
              f"STAGES = {tuple(table['stages'])!r}\n"
              "STAGE_SPEC = {n: N(goal=r['goal'], complete_runs=frozenset(r['complete_runs']), improve=r['improve'] or None,"
              " reads=tuple(r['reads'])) for n, r in " + repr(rows) + ".items()}\n"
              + (f"PLANNING_CHOICE_STAGES = frozenset({table['planning_choice_stages']!r})\n" if planning_choice else ""))
    scripts = tmp / ("scripts" if planning_choice and not extra_run else "scripts-1.21.0" if not planning_choice else "scripts-extra")
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "shiploop_stage_spec.py").write_text(source)
    return scripts


_TABLE_TMP = tempfile.TemporaryDirectory()
unittest.addModuleCleanup(_TABLE_TMP.cleanup)
CURRENT_TABLE = stage_table_dir(Path(_TABLE_TMP.name))
OLD_TABLE = stage_table_dir(Path(_TABLE_TMP.name), planning_choice=False)

_REPLAYS: dict[tuple, dict] = {}


def run_dir_of(alias: str) -> Path:
    return FIXTURES / alias / ".shiploop-runs" / "work-1" / "run"


def replay(alias: str, **kwargs) -> dict:
    """{block, metrics, tools, out, run_dir} for one extract: the ToolLog is the one metrics.collect fills."""
    key = (alias, tuple(sorted(kwargs.items())))
    if key not in _REPLAYS:
        fidelity = fidelity_module()
        out, run_dir = FIXTURES / alias, run_dir_of(alias)
        tools = metrics.ToolLog()
        collected = metrics.collect(out, run_dir, tools=tools)
        options = {"engine_scripts": CURRENT_TABLE, "exporter": EXPORTER, **kwargs}
        _REPLAYS[key] = {"block": fidelity.build(out, run_dir, tools, **options), "metrics": collected, "tools": tools,
                         "out": out, "run_dir": run_dir}
    return _REPLAYS[key]


def command_at(alias: str, number: int) -> str:
    """The command of the tool call at one line of an extract's events.jsonl."""
    for found, event in metrics.events(FIXTURES / alias / "events.jsonl"):
        if found != number:
            continue
        if event.get("type") == "assistant":
            return next(b["input"]["command"] for b in event["message"]["content"] if b.get("type") == "tool_use")
        return event["rawInput"]["command"]
    raise AssertionError(f"{alias} has no event {number}")


def zsh_wrap(script: str) -> str:
    """A script as Codex prints it: the argv of its shell, `/bin/zsh -lc "<script>"`, quotes and backslashes escaped."""
    return '/bin/zsh -lc "' + script.replace("\\", "\\\\").replace('"', '\\"') + '"'


class ToolLogRecordTest(unittest.TestCase):
    """metrics.ToolLog keeps what the fidelity block reads, and nothing else about it changes."""

    def test_a_call_keeps_its_event_number_tool_command_and_paths_in_order(self):
        log = metrics.ToolLog()
        log.call(10.5, "c1", "Bash", {"command": "echo hi"}, event=7)
        log.call(11.0, "c2", "Edit", {"file_path": "/a/b.md", "old_string": "x"}, event=9)
        log.call(12.0, "c3", "write", {"path": "/c/d.md"}, event=11)
        self.assertEqual(log.sequence, [
            {"event": 7, "t": 10.5, "tool": "Bash", "command": "echo hi", "paths": []},
            {"event": 9, "t": 11.0, "tool": "Edit", "command": "", "paths": ["/a/b.md"]},
            {"event": 11, "t": 12.0, "tool": "write", "command": "", "paths": ["/c/d.md"]}])

    def test_a_codex_file_change_names_its_first_path_twice_and_it_is_one_path(self):
        log = metrics.ToolLog()
        log.call(1.0, "item_1", "search_replace", {"target_file": "/w/a.json", "paths": ["/w/a.json", "/w/b.json"]}, event=3)
        self.assertEqual(log.sequence[0]["paths"], ["/w/a.json", "/w/b.json"])

    def test_a_path_field_that_is_not_a_list_of_strings_names_no_path(self):
        log = metrics.ToolLog()
        log.call(1.0, "c", "write", {"paths": "abc", "path": None, "file_path": 3}, event=1)
        log.call(2.0, "d", "write", {"paths": ["/x", 4, "", "/x", "/y"]}, event=2)
        self.assertEqual([c["paths"] for c in log.sequence], [[], ["/x", "/y"]])

    def test_two_calls_that_reuse_one_id_are_both_kept(self):
        # Codex numbers its calls again in each session, so metrics.ToolLog.calls holds the later one only.
        log = metrics.ToolLog()
        log.call(1.0, "item_1", "run_terminal_command", {"command": "ls"}, event=3)
        log.call(9.0, "item_1", "run_terminal_command", {"command": "pwd"}, event=40)
        self.assertEqual([c["event"] for c in log.sequence], [3, 40])
        self.assertEqual(len(log.calls), 1)

    def test_a_call_without_an_event_number_is_still_recorded(self):
        log = metrics.ToolLog()
        log.call(1.0, "c", "Bash", {"command": "ls"})
        self.assertIsNone(log.sequence[0]["event"])

    def test_a_refusal_keeps_its_whole_first_line_beside_the_cut_one_and_failures_keep_their_shape(self):
        log = metrics.ToolLog()
        log.call(1.0, "c1", "Bash", {"command": "python3 /x/shiploop complete --run-dir r"}, event=3)
        line = "ShipLoop navigator: " + "evidence " * 40
        log.result("c1", line + "\nRead the current packet with next; fix it.", 1, event=4)
        self.assertEqual(log.failures, [{"verb": "complete", "exit": 1, "line": line[:200]}])
        self.assertEqual(log.failure_events, [{"event": 4, "line": line.strip()}])
        self.assertGreater(len(line), 200)

    def test_failure_events_stay_in_step_with_failures_for_every_way_a_failure_is_found(self):
        log = metrics.ToolLog()
        log.call(1.0, "c1", "Bash", {"command": "python3 /x/shiploop complete --run-dir r"}, event=3)
        log.call(2.0, "c2", "Bash", {"command": "python3 /x/shiploop next --run-dir r"}, event=5)
        log.call(3.0, "c3", "Bash", {"command": "ls"}, event=7)
        log.result("c1", "ShipLoop navigator: one\n", None, event=4)   # a refusal behind a pipe: no exit shown
        log.result("c2", "boom: required field\n", 2, event=6)         # a nonzero exit of a ShipLoop verb, no refusal line
        log.result("c3", "ShipLoop navigator: not a failure of a ShipLoop call? it is, by its line\n", 0, event=8)
        self.assertEqual(len(log.failures), len(log.failure_events))
        self.assertEqual([f["event"] for f in log.failure_events], [4, 6, 8])

    def test_collect_fills_the_tool_log_it_is_given_and_still_works_without_one(self):
        alias = "r1-battleship-sonnet"
        log = metrics.ToolLog()
        given = metrics.collect(FIXTURES / alias, run_dir_of(alias), tools=log)
        plain = metrics.collect(FIXTURES / alias, run_dir_of(alias))
        self.assertIn(493, [c["event"] for c in log.sequence])
        self.assertEqual(given["shiploop_failures"], plain["shiploop_failures"])
        self.assertEqual(given["model_glue"], plain["model_glue"])
        self.assertEqual(len(log.failures), len(log.failure_events))

    def test_collect_records_no_fidelity_key_so_progress_py_and_the_other_callers_are_unchanged(self):
        alias = "r1-battleship-sonnet"
        self.assertNotIn("fidelity", metrics.collect(FIXTURES / alias, run_dir_of(alias)))


class SharedHelpersTest(unittest.TestCase):
    """One constant, one window rule and one path reader for the metrics and the fidelity block (review B11, B18)."""

    def test_the_not_applicable_prefix_is_one_constant_and_it_is_the_engines_own(self):
        engine = (ENGINE / "shiploop_item_scope.py").read_text()
        self.assertIn(f'NOT_APPLICABLE = "{metrics.NOT_APPLICABLE}"', engine)
        literal = "Not applicable to this item"
        self.assertEqual((ROOT / "test" / "shiploop_e2e" / "metrics.py").read_text().count(literal), 1,
                         "metrics.py defines the prefix once and the narrative reader uses the constant")
        self.assertNotIn(literal, (ROOT / "test" / "shiploop_e2e" / "fidelity.py").read_text(),
                         "fidelity.py uses metrics.NOT_APPLICABLE and does not repeat the literal")

    def test_the_narrative_reader_still_skips_the_engines_not_applicable_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            (run_dir / "results").mkdir(parents=True)
            for name, summary in (("a.md", "Not applicable to this item: no tests"), ("b.md", "did the work")):
                (run_dir / "results" / name).write_text("```shiploop-state\n" + json.dumps(
                    {"result": {"summary": summary, "headline": "h"}}) + "\n```\n")
            self.assertEqual(metrics.narrative(Path(tmp), run_dir)["results"], 1)

    def test_a_stage_window_holds_its_end_and_not_its_start(self):
        self.assertTrue(metrics.within(5.0, 4.0, 5.0))
        self.assertFalse(metrics.within(4.0, 4.0, 5.0))
        self.assertFalse(metrics.within(5.1, 4.0, 5.0))

    def test_an_event_on_a_stage_boundary_belongs_to_the_stage_that_ends_there(self):
        fidelity = fidelity_module()
        stamps = {1: 10.0, 2: 10.5, 3: 0.0, 4: 25.0}
        windows = [(0.0, 10.0, 0.0), (10.0, 20.0, 10.0)]
        self.assertEqual([fidelity.stage_of(n, stamps, ["a", "b"], windows) for n in (1, 2, 3, 4, 9)], ["a", "b", None, None, None])

    def test_the_target_of_a_call_is_the_first_path_target_paths_names(self):
        log = metrics.ToolLog()
        log.call(1.0, "c1", "Read", {"paths": ["/r/.shiploop-runs/w/run/packets/nav-1.md"]}, event=1)
        self.assertTrue(log.calls["c1"]["packet"])
        self.assertEqual(log.calls["c1"]["file"], "/r/.shiploop-runs/w/run/packets/nav-1.md")
        log.call(2.0, "c2", "Read", {"target_file": "/a/b.md", "paths": ["/c/d.md"]}, event=2)
        self.assertEqual(log.calls["c2"]["file"], "/a/b.md")
        log.call(3.0, "c3", "Bash", {"command": "ls"}, event=3)
        self.assertEqual(log.calls["c3"]["file"], "")


class UnwrapTest(unittest.TestCase):
    def setUp(self):
        self.fidelity = fidelity_module()

    def test_a_leading_shell_wrapper_is_stripped_in_each_shape_codex_and_models_write(self):
        cases = {
            '/bin/zsh -lc "git commit -m x"': "git commit -m x",
            "/bin/bash -c 'pkill -f node'": "pkill -f node",
            'sh -c "echo a; git add -A"': "echo a; git add -A",
            "zsh -c 'ls'": "ls",
            '/bin/zsh -lc "echo \\"quoted\\" && ls"': 'echo "quoted" && ls',
        }
        for wrapped, inner in cases.items():
            with self.subTest(wrapped=wrapped):
                self.assertEqual(self.fidelity.unwrap_shell(wrapped), inner)

    def test_a_wrapper_whose_quoting_is_concatenated_is_unwrapped_by_the_shells_own_rules(self):
        # Review A11: 34 of the 1356 Codex commands of the 1.21.0 run write "..."'...' and were not unwrapped by the regular expression.
        wrapped = "/bin/zsh -lc \"git commit -m x; P=\"'$HOME'"
        self.assertEqual(self.fidelity.unwrap_shell(wrapped), "git commit -m x; P=$HOME")
        self.assertEqual(self.fidelity.commit_forms(wrapped), ["git commit"])
        self.assertEqual(self.fidelity.unwrap_shell("bash -c 'echo a' extra"), "bash -c 'echo a' extra", "more than one script is no wrapper")
        self.assertEqual(self.fidelity.unwrap_shell('bash -c "a" && echo "b"'), 'bash -c "a" && echo "b"')

    def test_a_wrapper_the_shell_cannot_read_is_stripped_by_pattern_when_it_spans_the_command(self):
        # Unbalanced quoting (a model's `it's` inside single quotes): shlex fails, the pattern still finds the wrapper.
        wrapped = "bash -c 'git commit -m it's'"
        self.assertEqual(self.fidelity.unwrap_shell(wrapped), "git commit -m it's")
        self.assertEqual(self.fidelity.commit_forms(wrapped), ["git commit"])
        self.assertEqual(self.fidelity.unwrap_shell("bash -c 'git commit -m it's' && ls"), "bash -c 'git commit -m it's' && ls")

    def test_every_wrapped_command_of_the_codex_extract_is_unwrapped(self):
        # A heredoc body the extractor cut can unbalance the quoting of its wrapper (21 of them), so only the uncut ones are asserted; on the
        # uncut run folder all 1356 wrapped commands of the 1.21.0 run unwrap (checked by the journal's run, not by this test).
        wrapped = [c["command"] for c in replay(CODEX, engine_scripts=OLD_TABLE)["tools"].sequence
                   if c["command"].startswith("/bin/zsh -lc ") and "[body cut]" not in c["command"]]
        self.assertGreater(len(wrapped), 500)
        left = [c[:60] for c in wrapped if self.fidelity.unwrap_shell(c).startswith("/bin/zsh -lc ")]
        self.assertEqual(left, [])
        # and at least one of them is of the concatenated form the regular expression could not read
        self.assertTrue([c for c in wrapped if re.search(r"\"'", c)])

    def test_a_command_that_is_not_one_wrapper_is_returned_as_it_is(self):
        for command in ("git commit -m x", "cd x && bash -c 'ls'", "python3 -c 'print(1)'", "bash script.sh", "echo \"bash -c 'x'\"",
                        '/bin/zsh -lc "unterminated', ""):
            with self.subTest(command=command):
                self.assertEqual(self.fidelity.unwrap_shell(command), command)

    def test_the_unwrap_makes_a_first_position_commit_visible_where_the_frozen_glue_reader_sees_none(self):
        wrapped = '/bin/zsh -lc "git commit -m x"'
        self.assertEqual(metrics.glue_reasons(wrapped), [], "the frozen reader is anchored and does not read inside the wrapper")
        self.assertEqual(self.fidelity.commit_forms(wrapped), ["git commit"])
        self.assertEqual(self.fidelity.commit_forms('/bin/zsh -lc "cd w && git -C w add -A && git -C w commit -q -m y"'),
                         ["git add", "git commit"])
        # Review A7: a subcommand that is not add or commit is not a commit form, whatever else the line says.
        for command in ("git worktree add ../w", "git remote add origin x", "git notes add -m x", "git submodule add url y",
                        "git log --grep add", "git diff --stat; git show HEAD -- commit.md", "git commit-tree abc", "git stash",
                        'echo "git commit -m x"', "echo git add"):
            with self.subTest(command=command):
                self.assertEqual(self.fidelity.commit_forms(command), [])
        # Quoted text that says git is no command; a command that follows a quoted string on the same line still is.
        self.assertEqual(self.fidelity.commit_forms('echo "done; git commit -m x"'), [])
        self.assertEqual(self.fidelity.commit_forms('git commit -m "a; git add b"'), ["git commit"])
        # a commit after then, do, else, an opening parenthesis, env, xargs or a variable assignment is found.
        for command, forms in (("if x; then git commit -m y; fi", ["git commit"]), ("for f in a; do git add $f; done", ["git add"]),
                               ("(git add -A)", ["git add"]), ("env GIT_AUTHOR_NAME=a git commit -m x", ["git commit"]),
                               ("echo a | xargs git add", ["git add"]), ("GIT_AUTHOR_NAME=a git commit -m x", ["git commit"]),
                               ("x || git commit -m y", ["git commit"])):
            with self.subTest(command=command):
                self.assertEqual(self.fidelity.commit_forms(command), forms)
        # The form is the subcommand, not a word of the path or the message.
        self.assertEqual(self.fidelity.commit_forms('git -C /x/add-dir commit -q -m "test: add the thing"'), ["git commit"])
        self.assertEqual(self.fidelity.commit_forms('git -c user.name=a -c user.email=b add -A && git commit -m "add x"'),
                         ["git add", "git commit"])

    def test_real_codex_command_strings_of_the_1_21_0_run(self):
        # Event 731 of v1210-battleship-luna-xhigh feeds a report to the Until Loop runtime through a heredoc whose prose says
        # "; git diff --check passed. Scoped commit": the frozen reader takes that sentence for a commit, the unwrapped one does not.
        long = command_at(CODEX, 731)
        self.assertTrue(long.startswith('/bin/zsh -lc "'))
        self.assertEqual(metrics.glue_reasons(long), ["git commit/add by the model"])
        self.assertEqual(self.fidelity.commit_forms(long), [])
        # Event 82 writes SHIPLOOP.md and docs/shiploop/README.md with heredocs: files of the product, not script-owned.
        self.assertEqual(self.fidelity.shell_edits(command_at(CODEX, 82)), [])
        for number in (82, 731):
            with self.subTest(event=number):
                self.assertEqual(self.fidelity.name_kills(command_at(CODEX, number)), [])


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.fidelity = fidelity_module()

    def test_the_classes_of_the_round_1_sonnet_run_split_notes_from_files(self):
        evidence = replay("r1-battleship-sonnet")["block"]["evidence"]
        self.assertEqual(evidence["counts"], {"script": 15, "loop": 7, "file": 1, "note": 12, "sentence": 0, "skipped": 2,
                                              "unclassified": 0})
        self.assertEqual(len(evidence["stages"]), 37)
        self.assertEqual(sum(evidence["counts"].values()), 37)

    def test_the_classes_of_the_round_3_sonnet_run_match_the_audit_once_notes_and_files_are_added(self):
        counts = replay("r3-battleship-sonnet")["block"]["evidence"]["counts"]
        self.assertEqual((counts["script"], counts["loop"], counts["file"] + counts["note"], counts["sentence"]), (14, 7, 12, 3))
        self.assertEqual((counts["file"], counts["note"]), (8, 4))

    def test_every_saved_claude_run_classes_every_accepted_action_once(self):
        expected = {"r1-battleship-sonnet": 37, "r2-battleship-sonnet": 36, "r3-battleship-sonnet": 36, "r1-checkers-sonnet": 36,
                    "r2-checkers-sonnet": 37, "r3-checkers-sonnet": 38, "v1230-battleship-sonnet": 38}
        for alias, rows in expected.items():
            with self.subTest(run=alias):
                evidence = replay(alias)["block"]["evidence"]
                self.assertEqual((len(evidence["stages"]), sum(evidence["counts"].values())), (rows, rows))
                self.assertEqual(len({row["action"] for row in evidence["stages"]}), rows)

    def test_the_engines_not_applicable_entries_are_skipped_and_the_prefix_is_the_engines_own(self):
        source = (ENGINE / "shiploop_item_scope.py").read_text()
        self.assertIn(f'NOT_APPLICABLE = "{metrics.NOT_APPLICABLE}"', source)
        for alias, skipped in (("r1-battleship-sonnet", 2), ("r3-battleship-sonnet", 0)):
            with self.subTest(run=alias):
                self.assertEqual(replay(alias)["block"]["evidence"]["counts"]["skipped"], skipped)

    def test_a_stage_that_cites_only_its_own_packet_inbox_or_result_is_a_sentence_and_a_note_is_not_a_file(self):
        rows = {r["stage"]: r for r in replay("r3-battleship-sonnet")["block"]["evidence"]["stages"]}
        self.assertEqual(rows["intake"]["class"], "sentence")
        self.assertEqual(rows["intake"]["refs"], {"own": 1, "note": 0, "outside": 0})
        notes = [r for r in replay("r1-battleship-sonnet")["block"]["evidence"]["stages"] if r["class"] == "note"]
        self.assertEqual(len(notes), 12)
        for row in notes:
            self.assertEqual(row["refs"]["outside"], 0)
            self.assertGreaterEqual(row["refs"]["note"], 1)

    def test_a_note_with_a_real_file_beside_it_is_a_file_and_the_note_still_counts_in_refs(self):
        mixed = [r for r in replay("r3-battleship-sonnet")["block"]["evidence"]["stages"]
                 if r["class"] == "file" and r["refs"]["note"] and r["refs"]["outside"]]
        self.assertTrue(mixed, "the audit found notes beside one other file in the round-3 runs")

    def test_script_beats_loop_beats_file_and_the_records_list_keeps_what_the_class_hides(self):
        rows = replay("r3-battleship-sonnet")["block"]["evidence"]["stages"]
        both = [r for r in rows if "improve" in r["records"] and {"verify", "lint", "loop", "backchain"} & set(r["records"])]
        self.assertTrue(both, "a reflect-and-revise with a verify record and an Improve child reads script")
        for row in both:
            self.assertEqual(row["class"], "script")
        loops = [r for r in rows if r["class"] == "loop"]
        self.assertEqual(len(loops), 7)
        for row in loops:
            self.assertEqual(row["records"], ["improve"])
        counts = replay("r3-battleship-sonnet")["block"]["evidence"]["records"]
        self.assertEqual(set(counts), {"verify", "step-proof", "lint", "loop", "expectation", "backchain", "improve"})
        self.assertEqual(counts["improve"], 8, "7 loop rows and the reflect-and-revise that also carries a verify record")

    def test_an_improve_child_is_found_by_its_receipt_or_by_its_improve_results_entry(self):
        for how in ("receipt", "improve_results", "neither"):
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                run_dir = Path(tmp) / "run"
                run_dir.mkdir()
                state = {"status": "done", "history": [{"action": "nav-1", "stage": "spec", "outcome": "done"}],
                         "accepted": {"nav-1": {"outcome": "done", "summary": "s", "evidence_refs": ["/r/run/results/nav-1.md"]}},
                         "improve_results": {"nav-1": {}} if how == "improve_results" else {}}
                if how == "receipt":
                    (run_dir / "improve" / "nav-1").mkdir(parents=True)
                    (run_dir / "improve" / "nav-1" / "receipt.md").write_text("receipt")
                row = self.fidelity.evidence(run_dir, state, None)["stages"][0]
                self.assertEqual((row["class"], row["records"]), (("sentence", []) if how == "neither" else ("loop", ["improve"])))

    def test_a_history_entry_with_no_accepted_result_is_unclassified_not_a_sentence(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = {"status": "active", "history": [{"action": "nav-1", "stage": "spec", "outcome": "done"}], "accepted": {}}
            evidence = self.fidelity.evidence(Path(tmp), state, None)
            self.assertEqual(evidence["counts"]["unclassified"], 1)
            self.assertEqual(evidence["stages"][0]["class"], "unclassified")
            self.assertIsNone(evidence["stages"][0]["refs"])

    def test_a_backchain_check_record_on_the_plan_action_is_listed(self):
        rows = {r["stage"]: r for r in replay("r1-battleship-sonnet")["block"]["evidence"]["stages"]}
        self.assertIn("backchain", rows["plan"]["records"])
        self.assertEqual(rows["plan"]["class"], "script")

    def test_declared_checks_come_from_the_stage_table_and_planning_review_none_reads_planning_as_judgement(self):
        stage = replay("r1-battleship-sonnet")["block"]["evidence"]
        declared = {}
        for row in stage["stages"]:
            declared.setdefault(row["stage"], row["declared"])
        self.assertEqual(declared["test-green"], "script-run")
        self.assertEqual(declared["spec"], "review loop")
        self.assertEqual(declared["intake"], "model judgement")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run_dir = out / ".shiploop-runs" / "work-1" / "run"
            run_dir.mkdir(parents=True)
            (out / "invocation.json").write_text(json.dumps({"planning_review": "none"}))
            store.write_record(run_dir / "state.md", {
                "status": "done", "planning_review": "none",
                "history": [{"action": "nav-1", "stage": "spec", "outcome": "done"}],
                "accepted": {"nav-1": {"outcome": "done", "summary": "s", "evidence_refs": []}}})
            evidence = self.fidelity.build(out, run_dir, None, engine_scripts=CURRENT_TABLE, exporter=EXPORTER)["evidence"]
        self.assertEqual({r["declared"] for r in evidence["stages"] if r["stage"] == "spec"}, {"model judgement"})

    def test_no_saved_run_declared_script_run_without_a_record_and_the_list_names_one_that_does(self):
        for alias in SAVED:
            with self.subTest(run=alias):
                self.assertEqual(replay(alias)["block"]["evidence"]["declared_script_run_without_record"], [])
        with tempfile.TemporaryDirectory() as tmp:
            shown = Path(tmp) / "r3-battleship-sonnet"
            self.copy_run("r3-battleship-sonnet", shown)
            run_dir = shown / ".shiploop-runs" / "work-1" / "run"
            # The test-green record, by stage: glob order differs by filesystem, and the first record on Linux was
            # static-checks, a stage this reader does not judge (see the next test), so CI failed where macOS passed.
            stages = {h["action"]: h["stage"] for h in metrics.engine_state(run_dir)["history"]}
            action = next(name for name in (path.name.split("-verify")[0] for path in sorted(run_dir.glob("tests/*-verify1.md")))
                          if stages.get(name) == "test-green")
            for sibling in run_dir.rglob(f"{action}*"):
                if sibling.is_file() and sibling.parent.name in ("tests", "lint", "quality"):
                    sibling.unlink()
            block = self.fidelity.build(shown, run_dir, metrics.ToolLog(), engine_scripts=CURRENT_TABLE, exporter=EXPORTER)
            self.assertIn("test-green", block["evidence"]["declared_script_run_without_record"])

    def run_state(self, history, accepted=None, lint="fix"):
        """A minimal state.md body: one history entry per (action, stage, outcome) and an accepted result for each."""
        return {"status": "done", "lint": lint,
                "history": [{"action": a, "stage": s, "outcome": o, "summary": ""} for a, s, o in history],
                "accepted": accepted if accepted is not None else {
                    a: {"outcome": o, "summary": "did it", "evidence_refs": ["/r/.shiploop-runs/w/worktree/x.md"]}
                    for a, s, o in history}}

    def automatic_validation_trace(self):
        return {"covers": True,
                "completes": [{"i": 1, "action": "nav-parent", "accepted": True,
                               "accepted_steps": [{"action": "nav-parent", "stage": "test-spec", "item": "W1", "outcome": "done"},
                                                  {"action": "nav-auto", "stage": "validate-existing", "item": "W1", "outcome": "done"}]}],
                "complete_attempts": [{"i": 1, "action": "nav-parent", "check_only": False, "held": False, "crashed": False, "exit": 0}],
                "packets": {}}

    def expectation_record(self, *, action="nav-auto", work_item="W1", results=None, schema=None):
        return {"schema": schema or shiploop_expectations.SCHEMA, "action": action, "work_item": work_item,
                "place": "checkout", "checkout": {},
                "results": results if results is not None else [{"id": "E1", "state": "absent", "exit": 0, "matches": True}]}

    def automatic_validation_evidence(self, trace, record, *, runs=None, summary="ShipLoop ran every expectation check"):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            if record is not None:
                record_path = run_dir / "expectations" / "nav-auto.md"
                record_path.parent.mkdir(parents=True)
                if record == "unreadable":
                    record_path.write_text("not a record\n")
                else:
                    record_path.write_text(store.dumps(record, "ShipLoop expectation checks"))
            state = self.run_state([("nav-auto", "validate-existing", "done")],
                                   accepted={"nav-auto": {"outcome": "done", "summary": summary, "evidence_refs": []}})
            state["history"][0]["workitem"] = "W1"
            declared = {"validate-existing": {"check": "script-run",
                                               "runs": list(runs or ("loop-terminal", "expectation-check"))}}
            with mock.patch.object(self.fidelity.run_trace, "read", return_value=trace):
                return self.fidelity.evidence(run_dir, state, declared)

    def test_a_traced_different_action_and_matching_expectations_waive_only_the_auto_loop_requirement(self):
        expected_broken = [{"id": "E1", "state": "broken", "exit": 1, "matches": True}]
        evidence = self.automatic_validation_evidence(self.automatic_validation_trace(),
                                                       self.expectation_record(results=expected_broken))
        row = evidence["stages"][0]
        self.assertEqual(row["needs"], ["expectation", "loop"])
        self.assertEqual(row["lacks"], [])
        self.assertEqual(row["waived"], ["loop"])
        self.assertEqual(evidence["declared_script_run_without_record"], [])

    def test_a_proven_auto_acceptance_keeps_other_declared_requirements(self):
        evidence = self.automatic_validation_evidence(self.automatic_validation_trace(), self.expectation_record(),
                                                       runs=("loop-terminal", "expectation-check", "test-rerun"))
        row = evidence["stages"][0]
        self.assertEqual(row["needs"], ["expectation", "loop", "verify"])
        self.assertEqual(row["lacks"], ["verify"])
        self.assertEqual(row["waived"], ["loop"])
        self.assertEqual(evidence["declared_script_run_without_record"], ["validate-existing"])

    def test_summary_or_a_model_callback_cannot_impersonate_the_auto_acceptance(self):
        summary_only = self.automatic_validation_trace()
        summary_only["completes"][0]["accepted_steps"] = []
        callback = self.automatic_validation_trace()
        callback["completes"] = [{"i": 1, "action": "nav-auto", "accepted": True,
                                  "accepted_steps": [{"action": "nav-auto", "stage": "validate-existing", "item": "W1", "outcome": "done"}]}]
        callback["complete_attempts"].append({"i": 2, "action": "nav-auto", "check_only": True, "held": False, "crashed": False,
                                               "exit": 0})
        empty_parent = self.automatic_validation_trace()
        empty_parent["completes"][0]["action"] = ""
        empty_parent["complete_attempts"][0]["action"] = ""
        for trace in (None, {"error": "trace unreadable"}, summary_only, callback, empty_parent,
                      {key: value for key, value in self.automatic_validation_trace().items() if key != "complete_attempts"}):
            with self.subTest(trace=trace):
                evidence = self.automatic_validation_evidence(trace, self.expectation_record())
                row = evidence["stages"][0]
                self.assertEqual(row["lacks"], ["loop"])
                self.assertNotIn("waived", row)
                self.assertEqual(evidence["declared_script_run_without_record"], ["validate-existing"])

    def test_a_packet_contradicts_an_automatic_validate_existing_acceptance(self):
        trace = self.automatic_validation_trace()
        trace["packets"] = {"nav-auto": [{"i": 2, "stage": "validate-existing"}]}
        evidence = self.automatic_validation_evidence(trace, self.expectation_record())
        self.assertEqual(evidence["stages"][0]["lacks"], ["loop"])
        self.assertNotIn("waived", evidence["stages"][0])

    def test_the_auto_acceptance_requires_a_readable_action_bound_nonempty_all_matching_expectation_record(self):
        cases = {
            "missing": None,
            "unreadable": "unreadable",
            "wrong action": self.expectation_record(action="nav-other"),
            "wrong work item": self.expectation_record(work_item="W2"),
            "old schema": self.expectation_record(schema="shiploop-expectations/v0"),
            "empty": self.expectation_record(results=[]),
            "failed": self.expectation_record(results=[{"id": "E1", "state": "works", "exit": 1, "matches": False}]),
            "missing matches": self.expectation_record(results=[{"id": "E1", "state": "works", "exit": 0}]),
        }
        for case, record in cases.items():
            with self.subTest(case=case):
                evidence = self.automatic_validation_evidence(self.automatic_validation_trace(), record)
                row = evidence["stages"][0]
                self.assertEqual(row["lacks"], ["expectation", "loop"] if case == "missing" else ["loop"])
                self.assertNotIn("waived", row)
                self.assertEqual(evidence["declared_script_run_without_record"], ["validate-existing"])

    def test_a_partial_trace_cannot_waive_the_loop_requirement(self):
        trace = self.automatic_validation_trace()
        trace["covers"] = False
        evidence = self.automatic_validation_evidence(trace, self.expectation_record())
        self.assertEqual(evidence["stages"][0]["lacks"], ["loop"])
        self.assertNotIn("waived", evidence["stages"][0])

    def test_a_held_command_cannot_prove_automatic_acceptance(self):
        trace = self.automatic_validation_trace()
        trace["complete_attempts"][0]["held"] = True
        evidence = self.automatic_validation_evidence(trace, self.expectation_record())
        self.assertEqual(evidence["stages"][0]["lacks"], ["loop"])
        self.assertNotIn("waived", evidence["stages"][0])

    def test_a_stage_declaring_two_scripts_is_listed_when_one_of_them_left_no_record(self):
        # Review A1: test-green and regression declare [lint-gate, test-loop]; a lint record alone must not satisfy them. The deletion
        # is exactly the review's: only tests/<action>-verify*.md of three stages. static-checks declares [quality-terminal,
        # test-rerun] in these saved runs' table; the 8-stage reader no longer knows quality-terminal (an inner stage's loop receipt
        # is loops/<action>-terminal.json, kind "loop"), so static-checks is not judged there and names the run in unmapped_runs.
        for alias in ("r3-battleship-sonnet", "r1-battleship-sonnet"):
            with self.subTest(run=alias), tempfile.TemporaryDirectory() as tmp:
                shown = Path(tmp) / alias
                self.copy_run(alias, shown)
                run_dir = shown / ".shiploop-runs" / "work-1" / "run"
                wanted = {"test-green", "regression", "static-checks"}
                actions = {h["action"]: h["stage"] for h in metrics.engine_state(run_dir)["history"] if h["stage"] in wanted}
                self.assertEqual(set(actions.values()), wanted)
                for action in actions:
                    for record in (run_dir / "tests").glob(f"{action}-verify*.md"):
                        record.unlink()
                block = self.fidelity.build(shown, run_dir, metrics.ToolLog(), engine_scripts=CURRENT_TABLE, exporter=EXPORTER)
                evidence = block["evidence"]
                self.assertEqual(sorted(set(evidence["declared_script_run_without_record"])), ["regression", "test-green"])
                self.assertIn("quality-terminal", evidence["unmapped_runs"])
                rows = [r for r in evidence["stages"] if r["action"] in actions]
                self.assertEqual({r["stage"]: r["lacks"] for r in rows}, {"test-green": ["verify"], "regression": ["verify"],
                                                                         "static-checks": None})
                self.assertEqual({r["class"] for r in rows if r["stage"] != "static-checks"}, {"script"},
                                 "the class still comes from the records that exist")
                self.assertEqual(replay(alias)["block"]["evidence"]["declared_script_run_without_record"], [])

    def test_the_kinds_a_stage_needs_come_from_the_runs_its_table_row_declares(self):
        declared = {"test": {"check": "script-run", "runs": ["loop-terminal", "lint-gate", "test-base", "test-loop"]},
                    "verify": {"check": "script-run", "runs": ["loop-terminal", "lint-gate", "test-rerun"]},
                    "implement": {"check": "script-run", "runs": ["loop-terminal", "lint-gate"]},
                    "document": {"check": "script-run", "runs": ["loop-terminal"]},
                    "intake": {"check": "model judgement", "runs": []}}
        run_dir = Path("/nonexistent-run-dir")
        state = self.run_state([("a", "test", "done"), ("b", "verify", "done"), ("c", "implement", "done"),
                                ("d", "document", "done"), ("e", "intake", "done")])
        rows = {r["stage"]: r for r in self.fidelity.evidence(run_dir, state, declared)["stages"]}
        self.assertEqual({k: (r["needs"], r["lacks"]) for k, r in rows.items()}, {
            "test": (["lint", "loop", "verify"], ["lint", "loop", "verify"]),
            "verify": (["lint", "loop", "verify"], ["lint", "loop", "verify"]),
            "implement": (["lint", "loop"], ["lint", "loop"]), "document": (["loop"], ["loop"]), "intake": ([], [])})

    def test_a_step_proof_receipt_satisfies_its_own_declared_check(self):
        declared = {"implement": {"check": "script-run", "runs": ["step-proof"]}}
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            tests = run_dir / "tests"
            tests.mkdir(parents=True)
            (tests / "nav-1-step-proof1.md").write_text("passed")
            evidence = self.fidelity.evidence(run_dir, self.run_state([("nav-1", "implement", "done")]), declared)

        row = evidence["stages"][0]
        self.assertEqual((row["records"], row["needs"], row["lacks"], row["class"]),
                         (["step-proof"], ["step-proof"], [], "script"))
        self.assertEqual(evidence["records"]["step-proof"], 1)
        self.assertEqual(evidence["declared_script_run_without_record"], [])
        self.assertEqual(evidence["unmapped_runs"], [])

    def test_a_missing_step_proof_receipt_leaves_its_declared_check_unsatisfied(self):
        declared = {"implement": {"check": "script-run", "runs": ["step-proof"]}}
        with tempfile.TemporaryDirectory() as tmp:
            evidence = self.fidelity.evidence(Path(tmp) / "run", self.run_state([("nav-1", "implement", "done")]), declared)

        row = evidence["stages"][0]
        self.assertEqual((row["needs"], row["lacks"]), (["step-proof"], ["step-proof"]))
        self.assertEqual(evidence["declared_script_run_without_record"], ["implement"])
        self.assertEqual(evidence["unmapped_runs"], [])

    def test_an_ordinary_verify_receipt_does_not_satisfy_a_declared_step_proof(self):
        declared = {"implement": {"check": "script-run", "runs": ["step-proof"]}}
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            tests = run_dir / "tests"
            tests.mkdir(parents=True)
            (tests / "nav-1-verify1.md").write_text("passed")
            evidence = self.fidelity.evidence(run_dir, self.run_state([("nav-1", "implement", "done")]), declared)

        row = evidence["stages"][0]
        self.assertEqual(row["records"], ["verify"])
        self.assertEqual((row["needs"], row["lacks"]), (["step-proof"], ["step-proof"]))
        self.assertEqual(evidence["declared_script_run_without_record"], ["implement"])
        self.assertEqual(evidence["unmapped_runs"], [])

    def test_a_run_with_the_lint_option_off_does_not_need_a_lint_gate_record(self):
        declared = {"implement": {"check": "script-run", "runs": ["lint-gate"]}, "test-green": {"check": "script-run", "runs": ["lint-gate", "test-loop"]}}
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            (run_dir / "tests").mkdir(parents=True)
            (run_dir / "tests" / "b-verify1.md").write_text("x")
            # test-green keeps its verify record, so with the lint option on it lacks the gate only; with it off it lacks nothing.
            for lint, listed in (("off", []), ("fix", ["implement", "test-green"]), ("report", ["implement", "test-green"])):
                with self.subTest(lint=lint):
                    state = self.run_state([("a", "implement", "done"), ("b", "test-green", "done")], lint=lint)
                    evidence = self.fidelity.evidence(run_dir, state, declared)
                    self.assertEqual(evidence["declared_script_run_without_record"], listed)
                    if lint == "off":
                        self.assertEqual([r["needs"] for r in evidence["stages"]], [[], ["verify"]])

    def test_a_declared_run_the_reader_does_not_know_is_not_judged_and_is_named(self):
        declared = {"test-green": {"check": "script-run", "runs": ["lint-gate", "future-run"]}}
        with tempfile.TemporaryDirectory() as tmp:
            evidence = self.fidelity.evidence(Path(tmp), self.run_state([("a", "test-green", "done")]), declared)
        self.assertEqual(evidence["declared_script_run_without_record"], [])
        self.assertEqual(evidence["stages"][0]["needs"], None)
        self.assertEqual(evidence["unmapped_runs"], ["future-run"])

    def test_a_stage_table_with_an_unknown_run_is_named_in_the_block_and_those_stages_are_not_judged(self):
        scripts = stage_table_dir(Path(_TABLE_TMP.name), extra_run="future-run")
        block = replay("r1-battleship-sonnet", engine_scripts=scripts)["block"]
        self.assertIn("future-run", block["unmeasured"]["declared.runs"])
        self.assertEqual(block["evidence"]["declared_script_run_without_record"], [])
        self.assertEqual({r["needs"] for r in block["evidence"]["stages"] if r["stage"] == "test-green"}, {None})

    def test_a_skipped_stage_declaring_scripts_is_not_listed_and_the_same_stage_not_skipped_is(self):
        declared = {"test-green": {"check": "script-run", "runs": ["lint-gate", "test-loop"]}}
        with tempfile.TemporaryDirectory() as tmp:
            for summary, listed in (("Not applicable to this item: no tests", []), ("did the work", ["test-green"])):
                with self.subTest(summary=summary):
                    state = self.run_state([("a", "test-green", "done")], accepted={"a": {"outcome": "done", "summary": summary, "evidence_refs": []}})
                    evidence = self.fidelity.evidence(Path(tmp), state, declared)
                    self.assertEqual(evidence["declared_script_run_without_record"], listed)
                    self.assertEqual(evidence["stages"][0]["class"], "skipped" if not listed else "sentence")

    def test_only_the_lint_gate_is_lint_evidence_an_advisory_pass_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            (run_dir / "lint").mkdir(parents=True)
            state = self.run_state([("nav-1", "implement", "done")])
            for name in ("nav-1.md", "nav-1.1.md", "nav-1.2.md", "nav-1-inventory.md"):
                (run_dir / "lint" / name).write_text("advisory")
            row = self.fidelity.evidence(run_dir, state, None)["stages"][0]
            self.assertEqual((row["records"], row["class"]), ([], "file"))
            (run_dir / "lint" / "nav-1.gate1.md").write_text("gate")
            row = self.fidelity.evidence(run_dir, state, None)["stages"][0]
            self.assertEqual((row["records"], row["class"]), (["lint"], "script"))

    def test_an_until_loop_terminal_receipt_and_a_backchain_check_are_script_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            (run_dir / "loops").mkdir(parents=True)
            (run_dir / "backchain" / "nav-2").mkdir(parents=True)
            (run_dir / "loops" / "nav-1-terminal.json").write_text("{}")
            (run_dir / "loops" / "nav-1-contract.json").write_text("{}")  # the contract alone is ShipLoop's input, not a record
            (run_dir / "loops" / "nav-3-contract.json").write_text("{}")
            (run_dir / "backchain" / "nav-2" / "check-abc.json").write_text("{}")
            state = self.run_state([("nav-1", "verify", "done"), ("nav-2", "plan", "done"), ("nav-3", "test-spec", "done")])
            rows = {r["action"]: r for r in self.fidelity.evidence(run_dir, state, None)["stages"]}
            self.assertEqual((rows["nav-1"]["records"], rows["nav-1"]["class"]), (["loop"], "script"))
            self.assertEqual(rows["nav-3"]["records"], [])
            self.assertEqual((rows["nav-2"]["records"], rows["nav-2"]["class"]), (["backchain"], "script"))

    def test_a_ref_is_the_rows_own_only_when_it_names_the_rows_action(self):
        run = "/r/.shiploop-runs/w/run"
        cases = [(f"{run}/packets/nav-1.md", "own"), (f"{run}/packets/nav-1-improve.md", "own"), (f"{run}/inbox/nav-1.json", "own"),
                 (f"{run}/results/nav-1.md", "own"),
                 (f"{run}/results/nav-2.md", "outside"), (f"{run}/inbox/nav-12.json", "note"), (f"{run}/packets/nav-2.md", "outside"),
                 (f"{run}/notes/intake.md", "note"), ("/r/.shiploop-runs/w/worktree/docs/spec.md", "outside")]
        for ref, kind in cases:
            with self.subTest(ref=ref):
                found = self.fidelity._refs({"evidence_refs": [ref]}, "nav-1")
                self.assertEqual({k: v for k, v in found.items() if v}, {kind: 1})

    def test_a_stage_that_cites_another_actions_result_cites_a_file_not_nothing(self):
        # v1230-battleship-sonnet skill-validate cites the result of an earlier action: evidence of an earlier step, so not a sentence.
        rows = [r for r in replay("v1230-battleship-sonnet")["block"]["evidence"]["stages"] if r["stage"] == "skill-validate"]
        self.assertTrue(rows)
        self.assertEqual({r["class"] for r in rows}, {"file"})

    def test_a_blocked_stage_without_a_record_is_not_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run_dir = out / ".shiploop-runs" / "work-1" / "run"
            run_dir.mkdir(parents=True)
            store.write_record(run_dir / "state.md", {
                "status": "blocked",
                "history": [{"action": "nav-1", "stage": "system-test", "outcome": "blocked"}],
                "accepted": {"nav-1": {"outcome": "blocked", "summary": "access: waiting on login", "evidence_refs": []}}})
            evidence = self.fidelity.build(out, run_dir, None, engine_scripts=CURRENT_TABLE, exporter=EXPORTER)["evidence"]
        self.assertEqual(evidence["declared_script_run_without_record"], [])
        last = evidence["stages"][-1]
        self.assertEqual((last["stage"], last["outcome"]), ("system-test", "blocked"))

    def test_an_incompatible_stage_table_leaves_declared_unmeasured_with_the_reason_and_the_rest_stays_measured(self):
        block = replay("r1-battleship-sonnet", engine_scripts=OLD_TABLE)["block"]
        self.assertIn("PLANNING_CHOICE_STAGES", block["unmeasured"]["declared"])
        self.assertIsNone(block["evidence"]["declared_script_run_without_record"])
        self.assertTrue(all(row["declared"] is None for row in block["evidence"]["stages"]))
        self.assertEqual(block["evidence"]["counts"]["script"], 15)

    def test_a_missing_stage_table_or_exporter_is_unmeasured_with_a_reason_never_zero(self):
        for label, options, word in (("no table", {"engine_scripts": ROOT / "nowhere"}, "missing"),
                                     ("no exporter", {"exporter": ROOT / "nowhere" / "export.py"}, "exporter"),
                                     ("neither given", {"engine_scripts": None, "exporter": None}, "stage table")):
            with self.subTest(label):
                block = replay("r1-battleship-sonnet", **options)["block"]
                self.assertIn(word, block["unmeasured"]["declared"])
                self.assertIsNone(block["evidence"]["declared_script_run_without_record"])

    def test_the_codex_run_of_the_old_layout_classifies_from_files_alone(self):
        block = replay(CODEX, engine_scripts=OLD_TABLE)["block"]
        counts = block["evidence"]["counts"]
        self.assertEqual((counts["script"], counts["loop"], counts["file"] + counts["note"]), (8, 5, 10))
        self.assertEqual(sum(counts.values()), 23)

    def test_the_block_holds_no_packet_text(self):
        text = json.dumps(replay("r1-battleship-sonnet")["block"])
        self.assertNotIn("Result template:", text)
        self.assertNotIn("Reviewing the returned", text)

    def test_the_block_names_the_run_folder_and_the_home_folder_by_a_placeholder_not_by_the_machine(self):
        # Review A9/B: a block that names /Users/<name> is not portable. The saved extracts were already path-rewritten by extract.py, so
        # this runs on a copy whose events and state name the copy's real temporary path, as a live run's do.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "r1-battleship-sonnet"
            self.copy_run("r1-battleship-sonnet", out)
            real = str(out.resolve())
            for path in list(out.rglob("events.jsonl")) + list(out.rglob("state.md")):
                path.write_text(path.read_text().replace("/runs/r1-battleship-sonnet", real))
            run_dir = out / ".shiploop-runs" / "work-1" / "run"
            tools = metrics.ToolLog()
            metrics.collect(out, run_dir, tools=tools)
            block = self.fidelity.build(out, run_dir, tools, engine_scripts=CURRENT_TABLE, exporter=EXPORTER)
            text = json.dumps(block)
            self.assertNotIn(real, text)
            self.assertNotIn(tmp, text)
            edit = block["edits"]["script_owned"][0]
            self.assertTrue(edit["target"].startswith("<run>/.shiploop-runs/work-1/"), edit["target"])
            self.assertTrue(any("<run>/" in item["line"] for item in block["refusals"]["items"]))
            self.assertNotIn("/Users/", text)

    def test_portable_replaces_the_run_folder_first_and_then_the_home_folder_in_every_string(self):
        out = Path(tempfile.gettempdir()).resolve() / "case-folder"
        home = str(Path.home())
        value = {"a": f"{out}/work/x.md", "b": [f"{home}/skills/s.md", f"{out}"], "c": {"d": f"see {out}/y and {home}/z"}, "n": 3, "none": None}
        self.assertEqual(self.fidelity.portable(value, out), {"a": "<run>/work/x.md", "b": ["~/skills/s.md", "<run>"],
                                                              "c": {"d": "see <run>/y and ~/z"}, "n": 3, "none": None})
        # a run folder given as a relative path names no machine: its resolved form is not replaced (only the home folder is)
        resolved = str(Path("relative-case").resolve())
        self.assertEqual(self.fidelity.portable({"a": f"{resolved}/x", "b": "relative-case/x"}, Path("relative-case")),
                         {"a": f"{resolved}/x".replace(home, "~"), "b": "relative-case/x"})
        # the run folder is usually inside the home folder, and then it must become <run>, not ~/...
        inside = Path(home) / "x-case-folder"
        self.assertEqual(self.fidelity.portable({"a": f"{inside}/work/y", "b": f"{home}/other"}, inside), {"a": "<run>/work/y", "b": "~/other"})

    def test_a_private_prefix_of_the_run_folder_is_replaced_too(self):
        # macOS reports /var/folders/... as /private/var/folders/...; a model's command may carry either.
        out = Path(tempfile.gettempdir()).resolve() / "case-folder"
        plain = str(out)[len("/private"):] if str(out).startswith("/private/") else str(out)
        self.assertEqual(self.fidelity.portable({"a": f"{plain}/x"}, out), {"a": "<run>/x"})

    @staticmethod
    def copy_run(alias: str, target: Path) -> None:
        import shutil
        shutil.copytree(FIXTURES / alias, target)


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.fidelity = fidelity_module()

    def test_the_round_3_battleship_records_are_11_records_33_runs_5_commands_2_red_and_6_accepted_ran_stages(self):
        validation = replay("r3-battleship-sonnet")["block"]["validation"]
        self.assertEqual((validation["records"], validation["runs"], validation["distinct_commands"], validation["red"]),
                         (11, 33, 5, 2))
        self.assertEqual(validation["accepted_ran"]["stages"],
                         ["integration-verify", "regression", "static-checks", "test-green", "test-red", "verify"])
        self.assertEqual(validation["by_suite"]["focused"]["runs"], 19)
        self.assertEqual(validation["by_suite"]["regression"]["runs"], 6)
        check = validation["by_suite"]["check"]
        self.assertEqual((check["runs"], check["counts_null"], check["counted"]), (8, 7, 1))
        self.assertEqual(validation["schemas"], ["shiploop-test-loop/v1"])

    def test_the_2026_10_06_audit_is_reproduced_every_focused_and_regression_row_of_v1220_has_null_counts(self):
        validation = self.fidelity.validation(run_dir_of("v1220-battleship-sonnet"))
        self.assertEqual(validation["tests_ran_unmeasured"], 34)
        self.assertEqual(validation["by_suite"]["focused"]["counted"], 0)
        self.assertEqual(validation["by_suite"]["regression"]["counted"], 0)
        self.assertEqual((validation["by_suite"]["focused"]["counts_null"], validation["by_suite"]["regression"]["counts_null"]), (27, 7))

    def test_a_run_with_null_test_counts_says_so_in_unmeasured_and_never_reads_as_a_pass(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "run"
        import shutil
        shutil.copytree(FIXTURES / "v1220-battleship-sonnet", out)
        block = self.fidelity.build(out, out / ".shiploop-runs" / "work-1" / "run", None)
        self.assertEqual(block["validation"]["tests_ran_unmeasured"], 34)
        self.assertIn("counts are null", block["unmeasured"]["validation.counts"])
        self.assertIn("S-9", block["unmeasured"]["validation.counts"])

    def test_check_rows_are_judged_by_exit_code_so_their_null_counts_are_not_unmeasured_tests(self):
        validation = replay("r1-battleship-sonnet")["block"]["validation"]
        self.assertEqual(validation["by_suite"]["check"]["counts_null"], 6)
        self.assertEqual(validation["tests_ran_unmeasured"], 0)
        self.assertNotIn("validation.counts", replay("r1-battleship-sonnet")["block"]["unmeasured"])

    def test_current_v2_emitted_evidence_is_readable(self):
        import shiploop_test_loop as test_loop
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            writes, refusal = test_loop.verify(
                run_dir, {"repo": tmp}, "", "nav-current", "document",
                commands=[{"command": "printf '1 passed in 0.01s\\n'", "suite": "focused"}])
            self.assertEqual(refusal, "")
            for relative, text in writes.items():
                store.atomic_write_text(run_dir / relative, text)
            record = store.read_record(run_dir / test_loop.verify_path("nav-current", 1))
            self.assertEqual(record["schema"], "shiploop-test-loop/v2")
            validation = self.fidelity.validation(run_dir)
            self.assertEqual((validation["records"], validation["unread"], validation["runs"]), (1, 0, 1))
            self.assertEqual(validation["schemas"], ["shiploop-test-loop/v2"])
            self.assertEqual(validation["by_suite"]["focused"]["counted"], 1)

    def test_a_counted_row_that_ran_zero_tests_is_listed_not_passed(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run_dir = Path(tmp.name) / "run"
        (run_dir / "tests").mkdir(parents=True)
        record = {"action": "nav-1", "stage": "test-green", "schema": "shiploop-test-loop/v2", "passed": True,
                  "runs": [{"command": "node --test", "suite": "focused", "counts": {"ran": 0, "failed": 0}, "status": "passed"},
                           {"command": "node --test x", "suite": "focused", "counts": {"ran": 3, "failed": 0}, "status": "passed"}]}
        (run_dir / "tests" / "nav-1-verify1.md").write_text("```shiploop-state\n" + json.dumps(record) + "\n```\n")
        validation = self.fidelity.validation(run_dir)
        self.assertEqual(validation["by_suite"]["focused"]["zero_ran"], 1)
        self.assertEqual(validation["by_suite"]["focused"]["counted"], 2)

    def test_a_record_of_another_schema_or_that_cannot_be_read_is_not_read_and_is_counted_apart(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run_dir = Path(tmp.name) / "run"
        (run_dir / "tests").mkdir(parents=True)
        (run_dir / "tests" / "nav-1-verify1.md").write_text("```shiploop-state\n" + json.dumps(
            {"schema": "shiploop-test-loop/unknown", "runs": [{"command": "x", "suite": "focused", "counts": None}]}) + "\n```\n")
        (run_dir / "tests" / "nav-2-verify1.md").write_text("no fence here\n")
        validation = self.fidelity.validation(run_dir)
        self.assertEqual((validation["records"], validation["unread"], validation["runs"]), (2, 2, 0))
        block = self.fidelity.build(Path(tmp.name), run_dir, None)
        self.assertIn("not read", block["unmeasured"]["validation.unread"])

    def release_record(self, run_dir: Path, number: int, created_at: str | None, passed, where="returned-result", observed=True):
        record = {"schema": "shiploop-test-loop/v2", "action": "nav-rel", "stage": "release-verify", "passed": passed,
                  "runs": [{"command": "node --test", "suite": "check", "counts": None, "status": "passed" if passed else "failed"}]}
        if created_at:
            record["created_at"] = created_at
        if observed:
            record["observed"] = {"kind": "fast-forward-merge", **({"where": where} if where else {})}
        (run_dir / "tests").mkdir(parents=True, exist_ok=True)
        (run_dir / "tests" / f"nav-rel-verify{number}.md").write_text("```shiploop-state\n" + json.dumps(record) + "\n```\n")

    def test_the_release_verify_record_names_where_what_it_observed_and_its_own_passed(self):
        # Review A2/B1: the engine sets `observed` before it decides `passed`, so `where` alone is not a pass.
        for alias in ("r1-battleship-sonnet", "r3-checkers-sonnet"):
            with self.subTest(run=alias):
                self.assertEqual(replay(alias)["block"]["validation"]["release_verify"],
                                 {"where": "returned-result", "kind": "fast-forward-merge", "passed": True})
        self.assertIsNone(replay("v1230-battleship-sonnet")["block"]["validation"]["release_verify"])

    def test_a_failed_or_unknown_release_verify_record_is_shown_with_passed_false_or_null(self):
        for passed in (False, None):
            with self.subTest(passed=passed), tempfile.TemporaryDirectory() as tmp:
                run_dir = Path(tmp) / "run"
                self.release_record(run_dir, 1, "2026-10-09T10:00:00Z", passed, where="work-area")
                found = self.fidelity.validation(run_dir)["release_verify"]
                self.assertEqual(found, {"where": "work-area", "kind": "fast-forward-merge", "passed": passed})

    def test_the_release_verify_record_is_the_latest_by_created_at_then_by_number_never_by_file_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            self.release_record(run_dir, 10, "2026-10-09T10:00:00Z", True, where="old")     # verify10 sorts before verify2
            self.release_record(run_dir, 2, "2026-10-09T11:00:00Z", False, where="newest")
            self.assertEqual(self.fidelity.validation(run_dir)["release_verify"]["where"], "newest")
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            self.release_record(run_dir, 10, None, True, where="ten")
            self.release_record(run_dir, 2, None, False, where="two")
            self.assertEqual(self.fidelity.validation(run_dir)["release_verify"]["where"], "ten")

    def test_verify_notes_outside_tests_are_not_counted_as_unread(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            self.release_record(run_dir, 1, "2026-10-09T10:00:00Z", True)
            (run_dir / "notes").mkdir(parents=True)
            (run_dir / "notes" / "nav-rel-release-verify.md").write_text("# operator note mentioning verify\n")
            validation = self.fidelity.validation(run_dir)
            self.assertEqual((validation["records"], validation["unread"]), (1, 0))
            self.assertIsNone(self.fidelity.reader_disagreement(validation, metrics.verifications(run_dir)))

    def test_document_no_affected_rerun_waiver_scope_and_fail_closed_guards(self):
        declared = {
            "test": {"check": "script-run", "runs": ["test-loop"]},
            "document": {"check": "script-run", "runs": ["loop-terminal", "lint-gate", "test-rerun"]},
        }

        def build_evidence(*, lint_scope: str, prev_runs: list[dict] | None, doc_added: list[dict] | None = None):
            with tempfile.TemporaryDirectory() as tmp:
                run_dir = Path(tmp) / "run"
                for sub in ("results", "tests", "lint", "loops"):
                    (run_dir / sub).mkdir(parents=True)
                history = ([{"action": "nav-test", "stage": "test", "workitem": "W1", "outcome": "done"}]
                           if prev_runs is not None else [])
                history.append({"action": "nav-doc", "stage": "document", "workitem": "W1", "outcome": "done"})
                state = {
                    "status": "done", "stage": "done", "lint": "report",
                    "history": history,
                    "accepted": {
                        **({"nav-test": {"outcome": "done", "summary": "ran tests"}} if prev_runs is not None else {}),
                        "nav-doc": {"outcome": "done", "summary": "updated docs",
                                    **({"added_tests": doc_added} if doc_added is not None else {})},
                    },
                    "improve_results": {},
                }
                if prev_runs is not None:
                    (run_dir / "tests" / "nav-test-verify1.md").write_text(
                        "```shiploop-state\n" + json.dumps({
                            "schema": "shiploop-test-loop/v2", "action": "nav-test",
                            "stage": "test", "passed": True, "runs": prev_runs,
                        }) + "\n```\n"
                    )
                (run_dir / "lint" / "nav-doc.gate1.md").write_text(
                    "```shiploop-state\n" + json.dumps({
                        "action": "nav-doc", "stage": "document", "kind": "pass",
                        "block": f"ShipLoop lint\n{lint_scope}\nCoverage:\n- (none)\n",
                    }) + "\n```\n"
                )
                (run_dir / "loops" / "nav-doc-terminal.json").write_text("{}")
                return self.fidelity.evidence(run_dir, state, declared)

        docs_scope = "Scope: 2 files changed since the base (rename-aware):\n- M README.md\n- M docs/spec.md"
        code_scope = "Scope: 1 file changed since the base (rename-aware):\n- M src/app.py"
        zero_scope = "Scope: 0 files changed since the base (rename-aware):\n- (none)"
        focused_run = [{"command": "pytest", "suite": "focused", "counts": {"ran": 2, "failed": 0}, "status": "passed"}]
        check_run = [{"command": "rg -n docs", "suite": "check", "counts": None, "status": "passed"}]

        ev_docs_ok = build_evidence(lint_scope=docs_scope, prev_runs=focused_run)
        self.assertEqual(ev_docs_ok["declared_script_run_without_record"], [])
        self.assertEqual(ev_docs_ok["stages"][1]["waived"], ["verify"])

        ev_zero_ok = build_evidence(lint_scope=zero_scope, prev_runs=None)
        self.assertEqual(ev_zero_ok["declared_script_run_without_record"], [])
        self.assertEqual(ev_zero_ok["stages"][0]["waived"], ["verify"])

        ev_code_fail = build_evidence(lint_scope=code_scope, prev_runs=focused_run)
        self.assertEqual(ev_code_fail["declared_script_run_without_record"], ["document"])
        self.assertNotIn("waived", ev_code_fail["stages"][1])

        ev_check_fail = build_evidence(lint_scope=docs_scope, prev_runs=[*focused_run, *check_run])
        self.assertEqual(ev_check_fail["declared_script_run_without_record"], ["document"])
        self.assertNotIn("waived", ev_check_fail["stages"][1])

        ev_added_fail = build_evidence(lint_scope=docs_scope, prev_runs=focused_run, doc_added=[{"command": "pytest"}])
        self.assertEqual(ev_added_fail["declared_script_run_without_record"], ["document"])
        self.assertNotIn("waived", ev_added_fail["stages"][1])

    def test_an_observed_block_with_no_where_is_no_release_verify_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            self.release_record(run_dir, 1, "2026-10-09T10:00:00Z", True, where=None)
            self.assertIsNone(self.fidelity.validation(run_dir)["release_verify"])

    def test_accepted_ran_is_null_with_a_reason_when_no_row_carries_the_key(self):
        # The older saved runs and v1220 come from engines that do not write accepted_ran: not "0 stages".
        for alias in ("r1-battleship-sonnet", "r2-checkers-sonnet"):
            with self.subTest(run=alias):
                block = replay(alias)["block"]
                self.assertIsNone(block["validation"]["accepted_ran"])
                self.assertIn("accepted_ran", block["unmeasured"]["validation.accepted_ran"])
        block = replay("r3-battleship-sonnet")["block"]
        self.assertEqual(len(block["validation"]["accepted_ran"]["stages"]), 6)
        self.assertNotIn("validation.accepted_ran", block["unmeasured"])

    def test_zero_ran_is_null_for_a_suite_with_no_counted_row_and_a_count_otherwise(self):
        # v1220 Sonnet counts 0 of 42 rows: "zero-ran 0" would read as a measurement.
        for alias in V1220:
            with self.subTest(run=alias):
                suites = self.fidelity.validation(run_dir_of(alias))["by_suite"]
                self.assertEqual({name: s["zero_ran"] for name, s in suites.items()}, {"check": None, "focused": None, "regression": None})
        suites = replay("r3-battleship-sonnet")["block"]["validation"]["by_suite"]
        self.assertEqual(suites["focused"]["zero_ran"], 0)
        self.assertEqual((suites["check"]["counted"], suites["check"]["zero_ran"]), (1, 0))

    def test_the_validation_line_says_what_was_counted_and_what_was_not(self):
        lines = self.fidelity.lines(replay("r1-battleship-sonnet")["block"])
        self.assertEqual(lines[1], "validation 10 records / 29 runs / 6 commands: test counts unmeasured 0, zero-ran 0 of 23 counted, "
                                   "red 2; release-verify record: returned-result, passed true")
        heads = self.fidelity.build(FIXTURES / "v1220-battleship-sonnet", run_dir_of("v1220-battleship-sonnet"), None)
        self.assertEqual(self.fidelity.lines(heads)[1], "validation 15 records / 42 runs / 6 commands: test counts unmeasured 34, "
                                                         "zero-ran unmeasured (no row counted), red 2")
        r3 = self.fidelity.lines(replay("r3-battleship-sonnet")["block"])[1]
        self.assertIn(", accepted_ran at 6 stages", r3)
        self.assertIn("zero-ran 0 of 26 counted", r3)
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            self.release_record(run_dir, 1, "2026-10-09T10:00:00Z", False, where="work-area")
            block = self.fidelity.build(Path(tmp), run_dir, None)
            self.assertIn("; release-verify record: work-area, passed false", self.fidelity.lines(block)[1])
            self.assertNotIn("release verified", self.fidelity.lines(block)[1])

    def test_a_block_built_where_the_two_readers_disagree_names_both_values(self):
        run = replay("r1-battleship-sonnet")
        self.assertNotIn("validation.readers", run["block"]["unmeasured"])
        real = metrics.verifications(run["run_dir"])
        with mock.patch.object(metrics, "verifications", return_value={**real, "records": real["records"] + 1, "passed": real["passed"] - 1}):
            block = self.fidelity.build(run["out"], run["run_dir"], run["tools"], engine_scripts=CURRENT_TABLE, exporter=EXPORTER)
        note = block["unmeasured"]["validation.readers"]
        self.assertIn(f"records {real['records'] + 1} (metrics.verifications) vs {real['records']} (JSON)", note)
        self.assertIn(f"passed {real['passed'] - 1} (metrics.verifications) vs {real['passed']} (JSON)", note)
        self.assertNotIn("red", note, "only the figures that differ are named")

    def test_the_two_readers_agree_on_every_replay_so_no_run_carries_the_note(self):
        for alias in SAVED:
            with self.subTest(run=alias):
                self.assertNotIn("validation.readers", replay(alias)["block"]["unmeasured"])

    def test_a_run_directory_with_no_records_has_zero_of_them_and_no_run_directory_is_unmeasured(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        empty = Path(tmp.name) / "run"
        empty.mkdir()
        self.assertEqual(self.fidelity.validation(empty)["records"], 0)
        block = self.fidelity.build(Path(tmp.name), None, None)
        self.assertIsNone(block["validation"])
        self.assertIn("run directory", block["unmeasured"]["validation"])

    # The records the test stage's base run and mutation check write when they did nothing, as a live run recorded them
    # (the wording of shiploop_test_loop._base_run and shiploop_mutation._check).
    NO_BASE = "no item base was recorded (not a Git checkout, or the base was not captured)"

    def gate_record(self, run_dir: Path, name: str, schema: str, **fields):
        (run_dir / "tests").mkdir(parents=True, exist_ok=True)
        record = {"schema": schema, "action": "nav-t", "stage": "test", "work_item": "W1", "passed": True, **fields}
        (run_dir / "tests" / name).write_text("# ShipLoop record\n\n```shiploop-state\n" + json.dumps(record, indent=2) + "\n```\n")

    def test_a_base_run_or_mutation_record_that_says_skipped_is_a_gate_not_exercised(self):
        """X-2 / TD-5: every seeded slice recorded all three test-stage gates as silent no-ops with disposition passed, so
        no earlier baseline showed that the gate had not run. The block names them; a record that ran is not named."""
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            self.gate_record(run_dir, "nav-t-base1.md", "shiploop-test-base/v1", skipped=self.NO_BASE, disposition="passed", runs=[])
            self.gate_record(run_dir, "nav-t-mutation1.md", "shiploop-test-mutation/v1", skipped=self.NO_BASE, mutants=[])
            self.gate_record(run_dir, "nav-u-base1.md", "shiploop-test-base/v1", disposition="passed", runs=[{"command": "c"}])
            found = self.fidelity.gates_not_exercised(run_dir)
            self.assertEqual(found["records"], 3)
            self.assertEqual([(row["gate"], row["record"], row["work_item"]) for row in found["skipped"]],
                             [("base", "tests/nav-t-base1.md", "W1"), ("mutation", "tests/nav-t-mutation1.md", "W1")])
            self.assertTrue(all(row["reason"].startswith("no item base was recorded") for row in found["skipped"]))
            block = self.fidelity.build(Path(tmp), run_dir, None)
            self.assertEqual(block["validation"]["gates_not_exercised"], found["skipped"])
            line = self.fidelity.lines(block)[1]
            self.assertIn("; gates not exercised (a record that says skipped): base W1 (no item base was recorded), "
                          "mutation W1 (no item base was recorded)", line)

    def test_a_mutation_check_with_no_mutants_is_named_with_its_own_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            self.gate_record(run_dir, "nav-t-mutation1.md", "shiploop-test-mutation/v1",
                             skipped="no mutants: no changed product line matched an operator", mutants=[])
            line = self.fidelity.lines(self.fidelity.build(Path(tmp), run_dir, None))[1]
            self.assertIn("gates not exercised (a record that says skipped): mutation W1 (no mutants: no changed product "
                          "line matched an operator)", line)

    def test_a_record_the_engine_wrote_with_disposition_skipped_is_counted_and_a_proof_is_not(self):
        """TD-3 contract between the engine and this reader: shiploop_test_loop._base_run and shiploop_mutation.mutation_check
        write `disposition: skipped` (passed true, reason under `skipped`) for a gate that did nothing, and the same word
        `passed` a proof files stays `passed`.  The records here are the engine's own, not hand-written."""
        with mock.patch.object(sys, "path", [str(ENGINE), *sys.path]):
            import shiploop_mutation
            import shiploop_test_loop
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            (run_dir / "tests").mkdir(parents=True)
            state = {"repo": tmp, "history": [{"stage": "step-plan", "workitem": "W1", "action": "S1", "outcome": "done"}],
                     "accepted": {"S1": {"outcome": "done", "summary": "x", "test_commands": [], "test_commands_na": "docs"}}}
            record, refusal = shiploop_test_loop._base_run(run_dir, state, "W1", "nav-t", None)
            self.assertEqual((refusal, record["disposition"], record["passed"]), ("", "skipped", True))
            shiploop_test_loop.store.atomic_write_text(run_dir / "tests" / "nav-t-base1.md",
                                                       shiploop_test_loop.store.dumps(record, "test base"))
            shiploop_mutation.mutation_check(run_dir, state, "W1", "nav-t")
            self.assertEqual(shiploop_test_loop.store.read_record(run_dir / "tests" / "nav-t-mutation1.md")["disposition"],
                             "skipped")
            found = self.fidelity.gates_not_exercised(run_dir)
            self.assertEqual([(row["gate"], row["work_item"]) for row in found["skipped"]], [("base", "W1"), ("mutation", "W1")])
            self.gate_record(run_dir, "nav-u-base1.md", "shiploop-test-base/v1", disposition="passed", runs=[{"command": "c"}])
            self.assertEqual(len(self.fidelity.gates_not_exercised(run_dir)["skipped"]), 2)
            # A disposition with no reason is still a gate that did not run.
            self.gate_record(run_dir, "nav-v-base1.md", "shiploop-test-base/v1", disposition="skipped", runs=[])
            last = self.fidelity.gates_not_exercised(run_dir)["skipped"][-1]
            self.assertEqual((last["record"], last["reason"]), ("tests/nav-v-base1.md", "no reason recorded"))

    def test_runs_that_exercised_every_gate_and_the_saved_runs_print_no_gates_clause(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            self.gate_record(run_dir, "nav-t-base1.md", "shiploop-test-base/v1", disposition="passed", runs=[{"command": "c"}])
            self.assertEqual(self.fidelity.gates_not_exercised(run_dir), {"records": 1, "skipped": []})
            self.assertNotIn("gates not exercised", self.fidelity.lines(self.fidelity.build(Path(tmp), run_dir, None))[1])
        for alias in SAVED:
            with self.subTest(run=alias):
                self.assertEqual(replay(alias)["block"]["validation"]["gates_not_exercised"], [])
                self.assertNotIn("gates not exercised", "\n".join(self.fidelity.lines(replay(alias)["block"])))

    def test_gates_not_exercised_is_unmeasured_without_a_run_directory_and_ignores_unreadable_records(self):
        with self.assertRaises(self.fidelity.Unmeasured):
            self.fidelity.gates_not_exercised(None)
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            (run_dir / "tests").mkdir(parents=True)
            (run_dir / "tests" / "nav-t-base1.md").write_text("```shiploop-state\n{not json\n```\n")
            (run_dir / "tests" / "nav-t-verify1.md").write_text("no fence at all\n")
            self.assertEqual(self.fidelity.gates_not_exercised(run_dir), {"records": 0, "skipped": []})

    def test_the_regex_reader_and_the_json_reader_agree_on_every_saved_claude_and_v1220_run(self):
        for alias in SAVED + V1220:
            with self.subTest(run=alias):
                run_dir = run_dir_of(alias)
                regex = metrics.verifications(run_dir)
                validation = self.fidelity.validation(run_dir)
                self.assertEqual(validation["records"], regex["records"])
                self.assertEqual(validation["passed"], regex["passed"])
                self.assertEqual(validation["red"], regex["red"])
                self.assertEqual(validation["could_not_run"], regex["could_not_run"])
                self.assertEqual(validation["runs"], regex["commands"])
                self.assertEqual(validation["unread"], 0)


class EditsTest(unittest.TestCase):
    def setUp(self):
        self.fidelity = fidelity_module()

    def test_the_two_round_1_sed_edits_of_return_plan_are_the_only_script_owned_edits_of_saved_runs(self):
        found = {}
        for alias in SAVED:
            block = replay(alias)["block"]["edits"]
            if block["script_owned"]:
                found[alias] = [(e["event"], e["form"]) for e in block["script_owned"]]
        self.assertEqual(found, {"r1-battleship-sonnet": [(493, "sed -i")], "r1-checkers-sonnet": [(414, "sed -i")]})
        for alias in found:
            for edit in replay(alias)["block"]["edits"]["script_owned"]:
                self.assertTrue(edit["target"].endswith("return-plan.md"), edit)
                self.assertEqual(edit["tool"], "Bash")

    def test_the_python_heredoc_that_rewrote_return_plan_at_event_487_is_a_known_miss(self):
        command = command_at("r1-battleship-sonnet", 487)
        self.assertIn("return-plan.md", command)
        self.assertIn("open(", command)
        self.assertEqual(self.fidelity.shell_edits(command), [])
        self.assertNotIn(487, [e["event"] for e in replay("r1-battleship-sonnet")["block"]["edits"]["script_owned"]])

    def test_sed_in_place_and_redirects_on_script_owned_paths_are_edits_and_notes_inbox_and_the_product_are_not(self):
        run = "/runs/x/.shiploop-runs/work-1/run"
        cases = [
            (f"sed -i '' 's/a/b/' {run}/state.md", ["sed -i"]),
            (f"echo x > {run}/results/nav-1.md", [">"]),
            (f"echo x >> {run}/packets/nav-1.md", [">>"]),
            (f"printf x | tee {run}/tests/nav-1-verify1.md", ["tee"]),
            (f"cp /tmp/a {run}/quality/code-craft.md", ["cp"]),
            (f"mv {run}/lint/a.md /tmp/b", ["mv"]),
            (f"rm {run}/until-loop/innerloop-x.json", ["rm"]),
            (f"perl -pi -e 's/a/b/' {run}/state.md", ["perl -i"]),
            ("sed -i '' 's/a/b/' /runs/x/.shiploop-runs/work-1/return-plan.md", ["sed -i"]),
            (f"echo x > {run}/inbox/nav-1.json", []),
            (f"echo x > {run}/notes/intake.md", []),
            (f"echo x > {run}/scratch/sub.sh", []),
            (f"echo x > {run}/evidence/red.txt", []),
            ("echo x > /runs/x/.shiploop-runs/work-1/worktree/server.js", []),
            ("sed -i '' 's/a/b/' server.js", []),
            (f"rm {run}/notes/a.md > {run}/state.md", [">"]),
            (f"cat {run}/state.md", []),
            (f"grep -n a {run}/state.md > /tmp/out.txt", []),
            ("echo 'a > b' && ls", []),
        ]
        for command, forms in cases:
            with self.subTest(command=command):
                self.assertEqual([e["form"] for e in self.fidelity.shell_edits(command)], forms)

    def test_product_files_named_like_engine_files_are_not_script_owned_and_the_engines_own_directories_are(self):
        # Review A8: the frozen SHIPLOOP_OWNED matches start.json, packet.json, -terminal.json and until-loop anywhere.
        product = "/runs/x/.shiploop-runs/work-1/worktree"
        for path in (f"{product}/test/fixtures/start.json", f"{product}/src/packet.json", f"{product}/logs/run-terminal.json",
                     f"{product}/docs/until-loop.md", f"{product}/docs/shiploop/spec.md"):
            with self.subTest(path=path):
                self.assertEqual(self.fidelity.shell_edits(f"echo x > {path}"), [])
                log = metrics.ToolLog()
                log.call(1.0, "c", "Write", {"file_path": path}, event=1)
                self.assertEqual(self.fidelity.edits(log)["script_owned"], [])
        run = "/runs/x/.shiploop-runs/work-1/run"
        for path in (f"{run}/state.md", f"{run}/quality/nav-1-terminal.json", f"{run}/until-loop/innerloop-a.json",
                     f"{product}/.shiploop-improve/nav-1/nav-2/packet.json", f"{product}/.shiploop-improve/nav-1/nav-2/start.json",
                     "/w/repo/.shiploop/state.md"):
            with self.subTest(path=path):
                self.assertEqual([e["form"] for e in self.fidelity.shell_edits(f"echo x > {path}")], [">"])

    def test_every_path_the_frozen_set_flags_inside_a_run_or_improve_directory_is_flagged_here_too(self):
        run = "/runs/x/.shiploop-runs/work-1/run"
        for path in (f"{run}/state.md", f"{run}/results/nav-1.md", f"{run}/packets/nav-1.md", f"{run}/tests/nav-1-verify1.md",
                     f"{run}/quality/nav-1-terminal.json", f"{run}/until-loop/a.json", f"{run}/backchain/nav-1/until-loop-start-contract.json",
                     "/runs/x/.shiploop-runs/work-1/worktree/.shiploop-improve/nav-1/nav-2/packet.json",
                     "/runs/x/.shiploop-runs/work-1/worktree/.shiploop-improve/nav-1/nav-2/parent-return.md"):
            with self.subTest(path=path):
                self.assertTrue(metrics.SHIPLOOP_OWNED.search(path) and not metrics.MODEL_INPUT.search(path))
                self.assertTrue(self.fidelity.owned_path(path))

    def test_a_heredoc_marker_line_keeps_its_redirect_or_pipe_and_loses_only_the_body(self):
        run = "/runs/x/.shiploop-runs/work-1/run"
        cases = [(f"cat <<'EOF' > {run}/state.md\nbody > {run}/results/x.md\nEOF", [">"]),
                 (f"cat <<EOF | tee {run}/state.md\nbody\nEOF\nls", ["tee"]),
                 (f"cat > {run}/state.md <<'EOF'\nbody\nEOF", [">"]),
                 (f"cat <<'EOF' > {run}/notes/a.md\nsed -i x {run}/state.md\nEOF", [])]
        for command, forms in cases:
            with self.subTest(command=command):
                self.assertEqual([e["form"] for e in self.fidelity.shell_edits(command)], forms)

    def test_a_command_in_parentheses_names_its_target_without_the_parenthesis(self):
        run = "/runs/x/.shiploop-runs/work-1/run"
        found = self.fidelity.shell_edits(f"(echo x > {run}/state.md)")
        self.assertEqual([(e["form"], e["target"]) for e in found], [(">", f"{run}/state.md")])

    def test_perl_in_place_is_found_with_a_digit_flag_and_a_separator_inside_quotes_does_not_split_a_command(self):
        run = "/runs/x/.shiploop-runs/work-1/run"
        self.assertEqual([e["form"] for e in self.fidelity.shell_edits(f"perl -0pi -e 's/a/b/' {run}/state.md")], ["perl -i"])
        self.assertEqual([e["form"] for e in self.fidelity.shell_edits(f"sed -i 's/a;b|c&&d/e/' {run}/state.md")], ["sed -i"])
        self.assertEqual(self.fidelity.shell_edits(f'echo "x; sed -i s/a/b/ {run}/state.md"'), [])

    def test_the_known_misses_are_pinned_so_they_are_not_forgotten(self):
        run = "/runs/x/.shiploop-runs/work-1/run"
        # an edit by interpreter code (the round-1 heredoc), a shell apply_patch or git apply, a relative path after cd:
        self.assertEqual(self.fidelity.shell_edits(f'python3 - <<EOF\nopen("{run}/state.md", "w").write("x")\nEOF'), [])
        self.assertEqual(self.fidelity.shell_edits("git apply x.patch"), [])
        self.assertEqual(self.fidelity.shell_edits(f"apply_patch <<'PATCH'\n*** Update File: {run}/state.md\nPATCH"), [])
        self.assertEqual(self.fidelity.shell_edits(f"cd {run} && sed -i '' s/a/b/ state.md"), [])
        self.assertEqual(self.fidelity.shell_edits(f"cd {run} && echo x > state.md"), [])
        # a kill by numeric pid or by port is not a kill by name:
        for command in ("kill 67975 67993", "lsof -nP -iTCP:65440 -sTCP:LISTEN -t | xargs -r kill", "kill -9 $(lsof -ti :3000)"):
            self.assertEqual(self.fidelity.name_kills(command), [])
        # a ShipLoop verb a wrapper script hides: the refusal is counted from the result text, with the verb `unknown`.
        log = metrics.ToolLog()
        log.call(1.0, "w", "Bash", {"command": "cat > /r/run/scratch/sub.sh <<'EOF'\npython3 /x/shiploop complete \"$@\"\nEOF"}, event=1)
        log.call(2.0, "r", "Bash", {"command": "bash /r/run/scratch/sub.sh nav-1 result.json"}, event=3)
        log.result("r", "ShipLoop navigator: result requires outcome and summary\n", 0, event=4)
        self.assertEqual([(f["verb"], f["exit"]) for f in log.failures], [("unknown", 0)])
        self.assertEqual(self.fidelity.refusals(log, Path("."), None, {})["count"], 1)

    def test_every_glue_write_hit_but_mkdir_and_a_copy_out_of_an_owned_path_is_also_a_script_owned_edit(self):
        # Review B4: model_glue's write reason is frozen and narrower than the edit list; where it fires on a real write it is listed here.
        run = "/runs/x/.shiploop-runs/work-1/run"
        corpus = [f"echo x > {run}/state.md", f"echo x >> {run}/packets/nav-1.md", f"cp /tmp/a {run}/packets/nav-1.md",
                  f"mv {run}/lint/a.md /tmp/b", f"rm {run}/until-loop/x.json", f"printf x | tee {run}/tests/nav-1-verify1.md",
                  f"cat <<'EOF' > {run}/results/nav-1.md\nbody\nEOF", f"cd /w && echo x > {run}/state.md"]
        corpus += [c["command"] for alias in SAVED for c in replay(alias)["tools"].sequence if c["command"]]
        checked = 0
        for command in corpus:
            if "shell write into a ShipLoop-owned path" not in metrics.glue_reasons(command):
                continue
            verbs = {m.group(0).split()[0] for m in metrics.GLUE_WRITE.finditer(metrics.shell_text(command))
                     if metrics.SHIPLOOP_OWNED.search(m.group(0)) and not metrics.MODEL_INPUT.search(m.group(0))}
            if verbs <= {"mkdir"}:
                continue
            checked += 1
            self.assertTrue(self.fidelity.shell_edits(command), command[:120])
        # 7 of the 8 constructed commands fire the glue reason (the heredoc-marker redirect is one the frozen reader cannot see, because
        # it drops the rest of the marker line); the saved runs add none, since model_glue is 0 on all of them for this reason.
        self.assertEqual(checked, 7)

    def test_the_three_workspace_files_are_matched_by_name_after_a_cd_and_a_product_file_is_not(self):
        for name in ("return-plan.md", "return-receipt.md", "workspace.md"):
            with self.subTest(name=name):
                forms = [e["form"] for e in self.fidelity.shell_edits(f"cd $WS && sed -i '' 's/a/b/' {name}")]
                self.assertEqual(forms, ["sed -i"])
        self.assertEqual(self.fidelity.shell_edits("cd w && sed -i '' 's/a/b/' README.md"), [])
        self.assertEqual(self.fidelity.shell_edits("cd w && sed -i '' 's/a/b/' my-return-plan.md.bak"), [])

    def test_variables_the_command_assigns_are_expanded_before_the_owned_set_is_read(self):
        command = 'R=/runs/x/.shiploop-runs/work-1/run; sed -i "" "s/a/b/" $R/state.md'
        self.assertEqual([e["form"] for e in self.fidelity.shell_edits(command)], ["sed -i"])
        self.assertEqual(self.fidelity.shell_edits('R=/runs/x/.shiploop-runs/work-1/run; echo hi > $R/notes/a.md'), [])

    def test_a_heredoc_body_is_a_document_and_not_a_command(self):
        command = "cat > $R/notes/a.md <<'EOF'\nsed -i x /runs/x/.shiploop-runs/work-1/run/state.md\npkill -f node\ngit commit\nEOF"
        self.assertEqual(self.fidelity.shell_edits(command), [])
        self.assertEqual(self.fidelity.name_kills(command), [])
        self.assertEqual(self.fidelity.commit_forms(command), [])

    def test_an_edit_tool_on_a_script_owned_path_is_an_edit_on_claude_and_codex_shapes(self):
        run = "/runs/x/.shiploop-runs/work-1/run"
        shapes = {
            "claude": ("Edit", {"file_path": f"{run}/state.md", "old_string": "a", "new_string": "b"}),
            "write": ("write", {"path": f"{run}/results/nav-1.md", "content": "x"}),
            "search-replace": ("search_replace", {"target_file": f"{run}/packets/nav-1.md"}),
            "codex": ("search_replace", {"target_file": f"{run}/backchain/nav-1/until-loop-start-contract.json",
                                         "paths": [f"{run}/backchain/nav-1/until-loop-start-contract.json"]}),
        }
        for shape, (tool, arg) in shapes.items():
            with self.subTest(shape=shape):
                log = metrics.ToolLog()
                log.call(1.0, "c", tool, arg, event=5)
                found = self.fidelity.edits(log)["script_owned"]
                self.assertEqual([(e["event"], e["tool"]) for e in found], [(5, tool)])
        log = metrics.ToolLog()
        log.call(1.0, "c", "write", {"path": f"{run}/inbox/nav-1.json"}, event=5)
        log.call(2.0, "d", "Write", {"file_path": f"{run}/scratch/sub.sh"}, event=6)
        log.call(3.0, "e", "Edit", {"file_path": "/runs/x/.shiploop-runs/work-1/worktree/server.js"}, event=7)
        log.call(4.0, "f", "Read", {"file_path": f"{run}/state.md"}, event=8)
        self.assertEqual(self.fidelity.edits(log)["script_owned"], [])

    def test_a_codex_file_change_naming_one_path_twice_is_one_edit(self):
        block = replay(CODEX, engine_scripts=OLD_TABLE)["block"]["edits"]
        self.assertEqual([(e["event"], e["tool"]) for e in block["script_owned"]], [(1012, "search_replace")])
        self.assertTrue(block["script_owned"][0]["target"].endswith("/until-loop-start-contract.json"))

    def test_name_pattern_kills_are_found_across_saved_runs_and_a_numeric_pid_kill_is_out_of_scope(self):
        found = {}
        for alias in SAVED:
            kills = replay(alias)["block"]["edits"]["name_kills"]
            if kills:
                found[alias] = [(k["event"], k["form"]) for k in kills]
        self.assertEqual(found, {
            "r2-checkers-sonnet": [(571, 'pkill -f "node server.js"')],
            "r3-checkers-sonnet": [(548, 'pkill -f "node server.js"')]})
        for command in ("kill 67975 67993", "kill $SERVER_PID", "kill $!", "kill -9 $(cat server.pid)", "echo pkill", "# pkill -f x",
                        "man pkill", "ls | grep killall",
                        # quoted text is not a command (review A6's false positives)
                        "echo 'a; pkill -f node'", 'echo "x | pkill -f server"', 'git commit -m "fix: stop; pkill -f node no longer used"',
                        "ps aux | grep node | while read p; do echo $p; done", "lsof -ti :3000 | xargs kill"):
            with self.subTest(command=command):
                self.assertEqual(self.fidelity.name_kills(command), [])

    def test_the_kill_forms_that_match_by_name(self):
        cases = {
            'pkill -f "node server.js"': ['pkill -f "node server.js"'],
            "a; pkill node": ["pkill node"],
            "a && killall -9 node": ["killall -9 node"],
            "kill $(pgrep -f server.js)": ["kill $(pgrep -f server.js)"],
            "pgrep -f server.js | xargs kill": ["pgrep -f server.js | xargs kill"],
            "sudo pkill -f x": ["pkill -f x"],
            '/bin/zsh -lc "pkill -f node"': ["pkill -f node"],
            "if lsof -i :3000; then pkill -f server.js; fi": ["pkill -f server.js"],
            "timeout 5 pkill -f server.js": ["pkill -f server.js"],
            "{ pkill -f server.js; }": ["pkill -f server.js"],
            "! pkill -f server.js": ["pkill -f server.js"],
            "echo node | xargs pkill -f": ["pkill -f"],
            "ps aux | grep node | awk '{print $2}' | xargs kill": ["ps aux | grep node | awk '{print $2}' | xargs kill"],
            # Review A6: a `ps | rg | awk | while read ... kill` pipeline verbatim.
            "ps aux | rg 'battleship-chrome' | rg -v rg | awk '{print $2}' | while read p; do kill \"$p\"":
                ["ps aux | rg 'battleship-chrome' | rg -v rg | awk '{print $2}' | while read p; do kill \"$p\""],
            'pkill -f "http-probe.mjs" 2>/dev/null || true': ['pkill -f "http-probe.mjs"'],
        }
        for command, forms in cases.items():
            with self.subTest(command=command):
                self.assertEqual(self.fidelity.name_kills(command), forms)

    def test_nothing_in_the_detectors_can_signal_a_process(self):
        # The kill detector only reads strings: os.kill, os.killpg and subprocess fail the test if the code under test reaches them.
        def refuse(*args, **kwargs):
            raise AssertionError("the fidelity detectors must not signal or start a process")

        with mock.patch.object(os, "kill", refuse), mock.patch.object(os, "killpg", refuse), \
                mock.patch("subprocess.run", refuse), mock.patch("subprocess.Popen", refuse):
            block = self.fidelity.edits(replay("r2-checkers-sonnet")["tools"])
            self.assertEqual(len(block["name_kills"]), 1)

    def test_model_commit_commands_are_listed_per_call_and_agree_with_the_frozen_glue_reader(self):
        for alias in SAVED:
            with self.subTest(run=alias):
                run = replay(alias)
                listed = [c["event"] for c in run["block"]["edits"]["model_commits"]]
                glue = [g for g in run["metrics"]["model_glue"] if "git commit/add by the model" in g["reasons"]]
                self.assertEqual(len(listed), len(glue), "one meaning of a model commit command: the frozen glue reader's")
                self.assertEqual(len(listed), len(set(listed)))
        forms = replay("r1-battleship-sonnet")["block"]["edits"]["model_commits"]
        self.assertEqual([(c["event"], c["forms"]) for c in forms], [(463, ["git add", "git commit"])])

    def test_the_lists_are_unmeasured_when_the_stream_holds_no_tool_call(self):
        for label, tools in (("empty log", metrics.ToolLog()), ("no log", None)):
            with self.subTest(label):
                block = self.fidelity.build(FIXTURES / "r1-battleship-sonnet", run_dir_of("r1-battleship-sonnet"), tools,
                                            engine_scripts=CURRENT_TABLE, exporter=EXPORTER)
                self.assertIsNone(block["edits"])
                self.assertIsNone(block["refusals"])
                self.assertIn("no tool call", block["unmeasured"]["edits"])
                self.assertIn("no tool call", block["unmeasured"]["refusals"])
                self.assertIsNotNone(block["evidence"], "the parts that read the run folder do not need the stream")

    def test_the_list_says_it_is_a_list_to_confirm_and_names_what_it_cannot_see(self):
        limits = replay("r1-battleship-sonnet")["block"]["edits"]["limits"]
        for phrase in ("a list to confirm", "no hit is not proof", "numeric pid", "apply_patch", "quoted text"):
            self.assertIn(phrase, limits)
        self.assertNotIn("lower bound", limits, "a hit can be quoted text, so the list is not a lower bound")


class LoopCommandsTest(unittest.TestCase):
    """The command the packet's loop block tells every host to run (2026-10-16; the one route, 2026-10-17) is the
    instructed step, not model-written glue, and the readers still tell the runtime's own calls apart."""

    RUN = "/work/.shiploop-runs/w1/run"
    SCRIPT = "/plugin/skills/improve/runtime/until-loop/scripts/until_loop_ephemeral.py"

    def setUp(self):
        self.fidelity = fidelity_module()
        sys.path.insert(0, str(ENGINE))
        import shiploop_loops as loops
        self.start = loops.start_command({"runtime_cli": self.SCRIPT}, Path(self.RUN) / "loops/nav-1-terminal.json",
                                         Path(self.RUN) / "loops/nav-1-contract.json")

    def test_the_printed_start_command_is_not_glue_a_script_edit_or_a_commit(self):
        self.assertEqual(self.start, f"python3 {self.SCRIPT} start --receipt {self.RUN}/loops/nav-1-terminal.json --directory {self.RUN}/loops "
                                     f"< {self.RUN}/loops/nav-1-contract.json")
        self.assertEqual(metrics.glue_reasons(self.start), [])
        self.assertEqual(self.fidelity.shell_edits(self.start), [])
        self.assertEqual(self.fidelity.commit_forms(self.start), [])

    def test_the_runtimes_own_next_call_is_still_the_improve_next_kind_and_start_is_plain(self):
        nxt = f"python3 {self.SCRIPT} next --state /tmp/innerloop-x.json"
        self.assertEqual(metrics.call_kind({"expanded": nxt, "command": nxt, "invoked": nxt}), "improve-next")
        self.assertEqual(metrics.call_kind({"expanded": self.start, "command": self.start, "invoked": self.start}),
                         "plain")


class RefusalsTest(unittest.TestCase):
    def setUp(self):
        self.fidelity = fidelity_module()

    def test_the_count_equals_the_number_of_shiploop_failures_on_every_run(self):
        for alias in SAVED:
            with self.subTest(run=alias):
                run = replay(alias)
                self.assertEqual(run["block"]["refusals"]["count"], len(run["metrics"]["shiploop_failures"]))
                self.assertEqual(len(run["block"]["refusals"]["items"]), run["block"]["refusals"]["count"])

    def test_the_four_repeats_of_the_saved_runs_are_found_and_nothing_else_repeats(self):
        found = {}
        for alias in SAVED:
            refusals = replay(alias)["block"]["refusals"]
            repeats = [item["event"] for item in refusals["items"] if item["repeat_of"] is not None]
            if repeats:
                found[alias] = [(refusals["items"][item["repeat_of"]]["event"], item["event"]) for item in refusals["items"]
                                if item["repeat_of"] is not None]
            self.assertEqual(refusals["repeated"], len(repeats))
        self.assertEqual(found, {"r1-battleship-sonnet": [(447, 449)], "r2-checkers-sonnet": [(237, 239), (384, 410)]})

    def test_each_refusal_names_its_verb_stage_and_line(self):
        items = replay("r2-checkers-sonnet")["block"]["refusals"]["items"]
        self.assertEqual([(i["event"], i["stage"]) for i in items],
                         [(99, "spec"), (237, "plan"), (239, "plan"), (384, "test-author"), (410, "test-author")])
        self.assertTrue(items[1]["line"].startswith("ShipLoop navigator: assumption A3 (open) needs exactly check, consumer, reason"))
        self.assertTrue(all(len(i["line"]) <= 200 for i in items))
        self.assertTrue(all(isinstance(i["verb"], str) for i in items))

    def test_a_refusal_found_by_a_nonzero_exit_without_a_refusal_line_is_counted_with_the_same_number_as_the_failures(self):
        run = replay("r2-battleship-sonnet")
        self.assertEqual(run["block"]["refusals"]["count"], 1)
        self.assertEqual(len(run["metrics"]["shiploop_failures"]), 1)

    def _items(self, lines, stages):
        """Refusals built by hand: a ToolLog fed refusal results at chosen events, joined to the given stage of each."""
        log = metrics.ToolLog()
        for index, line in enumerate(lines):
            log.call(float(index), f"c{index}", "Bash", {"command": "python3 /x/shiploop complete --run-dir r"}, event=10 * index)
            log.result(f"c{index}", line + "\n", 1, event=10 * index + 1)
        with mock.patch.object(self.fidelity, "stage_of", side_effect=lambda *a, **k: stages.pop(0)):
            return self.fidelity.refusals(log, Path("."), None, {})

    def test_a_changed_line_a_different_stage_or_an_unknown_stage_is_no_repeat(self):
        same = "ShipLoop navigator: " + "evidence " * 30
        self.assertEqual([i["repeat_of"] for i in self._items([same, same], ["plan", "plan"])["items"]], [None, 0])
        self.assertEqual([i["repeat_of"] for i in self._items([same, same], ["plan", "spec"])["items"]], [None, None])
        self.assertEqual([i["repeat_of"] for i in self._items([same, same], [None, None])["items"]], [None, None])
        self.assertEqual([i["repeat_of"] for i in self._items([same, same + "x"], ["plan", "plan"])["items"]], [None, None])

    def test_two_refusals_that_differ_only_after_the_200th_character_are_not_a_repeat(self):
        head = "ShipLoop navigator: evidence_refs cite files that do not exist: /runs/x/" + "a" * 150
        first, second = head + "/one.md", head + "/two.md"
        self.assertEqual(first[:200], second[:200])
        items = self._items([first, second], ["plan", "plan"])["items"]
        self.assertEqual([i["repeat_of"] for i in items], [None, None])
        self.assertEqual(items[0]["line"], items[1]["line"], "the recorded line is the 200-character one, like shiploop_failures")

    def test_a_partly_staged_run_keeps_the_count_it_can_flag_and_says_what_it_cannot(self):
        same = "ShipLoop navigator: " + "evidence " * 30
        found = self._items([same, same, same], ["plan", "plan", None])
        self.assertEqual(found["repeated"], 1)
        self.assertEqual([i["repeat_of"] for i in found["items"]], [None, 0, None])
        log = metrics.ToolLog()
        log.call(1.0, "c", "Bash", {"command": "ls"}, event=1)
        none = self.fidelity.refusals(log, Path("."), None, {})
        self.assertEqual((none["count"], none["repeated"]), (0, 0), "a stream with calls and no refusal is a measured none")

    def test_the_block_notes_a_partly_staged_refusal_list_and_stays_quiet_when_every_refusal_has_a_stage(self):
        run = replay("r2-checkers-sonnet")
        canned = {"count": 3, "repeated": 1, "unstaged": 1, "limits": "", "items": []}
        for unstaged, noted in ((1, True), (0, False)):
            with self.subTest(unstaged=unstaged), mock.patch.object(self.fidelity, "refusals", return_value={**canned, "unstaged": unstaged}):
                block = self.fidelity.build(run["out"], run["run_dir"], run["tools"], engine_scripts=CURRENT_TABLE, exporter=EXPORTER)
                self.assertEqual("refusals.stage" in block["unmeasured"], noted)
        self.assertNotIn("refusals.stage", run["block"]["unmeasured"])
        self.assertNotIn("refusals.repeated", run["block"]["unmeasured"])

    def test_the_refusals_part_says_what_it_cannot_see(self):
        found = self._items(["ShipLoop navigator: a"], ["plan"])
        self.assertIn("a repeat needs", found["limits"])
        self.assertIn("pointer", found["limits"])

    def test_a_repeat_is_of_the_refusal_just_before_it_and_not_of_an_earlier_one(self):
        same = "ShipLoop navigator: same"
        other = "ShipLoop navigator: other"
        items = self._items([same, other, same], ["plan", "plan", "plan"])["items"]
        self.assertEqual([i["repeat_of"] for i in items], [None, None, None])

    def test_the_stage_is_null_without_a_timeline(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "r2-checkers-sonnet"
        import shutil
        shutil.copytree(FIXTURES / "r2-checkers-sonnet", out)
        (out / "timeline.jsonl").unlink()
        run_dir = out / ".shiploop-runs" / "work-1" / "run"
        tools = metrics.ToolLog()
        metrics.collect(out, run_dir, tools=tools)
        refusals = self.fidelity.refusals(tools, out, run_dir, metrics.engine_state(run_dir))
        self.assertEqual(refusals["count"], 5)
        self.assertEqual({i["stage"] for i in refusals["items"]}, {None})
        self.assertIsNone(refusals["repeated"], "no refusal could be given a stage, so a repeat cannot be told: not 0")
        block = self.fidelity.build(out, run_dir, tools, engine_scripts=CURRENT_TABLE, exporter=EXPORTER)
        self.assertIn("no refusal could be given a stage", block["unmeasured"]["refusals.repeated"])
        self.assertIn("repeated unmeasured", self.fidelity.lines(block)[3])

    def test_a_refusal_behind_a_model_wrapper_script_is_found_from_the_result_text(self):
        # r3-battleship-sonnet wrapped the CLI in scratch scripts; the refusal at event 318 is read from the result.
        run = replay("r3-battleship-sonnet")
        self.assertEqual([i["event"] for i in run["block"]["refusals"]["items"]], [318])
        self.assertEqual(run["block"]["refusals"]["items"][0]["stage"], "test-green")


class EndStateTest(unittest.TestCase):
    def setUp(self):
        self.fidelity = fidelity_module()

    def test_a_blocked_run_records_blocked_by_awaiting_and_whether_it_stated_why_no_default_would_do(self):
        state = self.end_state_of([("blocked", {"blocked_by": "access", "awaiting": {"kind": "present", "no_default": "sign in first"}})],
                                  status="blocked")
        self.assertEqual((state["status"], state["blocked_by"]), ("blocked", "access"))
        self.assertEqual(state["awaiting"], {"kind": "present", "no_default": True})
        self.assertIsNone(state["unaccepted_stage"], "the model reported the block and ShipLoop recorded it")

    def test_a_stopped_run_with_an_active_engine_names_the_stage_it_never_accepted_and_claims_nothing(self):
        state = self.fidelity.end_state({"status": "active", "stage": "implement", "history": [], "accepted": {}})
        self.assertEqual((state["status"], state["unaccepted_stage"]), ("active", "implement"))
        self.assertEqual((state["blocked_by"], state["awaiting"], state["status_reason"]), (None, None, None))

    def test_a_done_run_reports_the_unverified_entries_and_their_owners(self):
        state = replay("r2-battleship-sonnet")["block"]["end_state"]
        self.assertEqual(state["status"], "done")
        # A user-owned item due at the handoff, which ran without restating the list. Before ShipLoop's restatement rule
        # (inner-loop d84d30a9) that is unknown, so it is not restated, not open (SPEC, 2026-10-26).
        self.assertEqual(state["unverified"], {"entries": 0, "owners": [], "not_restated": 1, "not_restated_due": ["handoff"]})
        empty = replay("r2-checkers-sonnet")["block"]["end_state"]["unverified"]
        self.assertEqual(empty, {"entries": 0, "owners": [], "not_restated": 0, "not_restated_due": []},
                         "an empty list says every request outcome was observed")

    def test_a_run_whose_results_carry_no_unverified_key_is_unmeasured_not_zero(self):
        block = replay("r1-battleship-sonnet")["block"]
        self.assertIsNone(block["end_state"]["unverified"])
        self.assertIn("unverified", block["unmeasured"]["end_state.unverified"])

    def end_state_of(self, entries, status="done"):
        """end_state on a state with one accepted result per (outcome, extra keys)."""
        history = [{"action": f"a{i}", "stage": "s", "outcome": o} for i, (o, _) in enumerate(entries)]
        accepted = {f"a{i}": {"outcome": o, "summary": "x", **extra} for i, (o, extra) in enumerate(entries)}
        return self.fidelity.end_state({"status": status, "history": history, "accepted": accepted})

    def test_the_last_unverified_list_wins_over_an_earlier_one(self):
        two = [{"outcome": "a", "owner": "user"}, {"outcome": "b", "owner": "ops"}]
        state = self.end_state_of([("done", {"unverified": two}), ("done", {"unverified": [two[0]]}), ("done", {})])
        self.assertEqual(state["unverified"], {"entries": 1, "owners": ["user"], "not_restated": 0, "not_restated_due": []})
        state = self.end_state_of([("done", {"unverified": [two[0]]}), ("done", {"unverified": two})])
        self.assertEqual(state["unverified"], {"entries": 2, "owners": ["ops", "user"], "not_restated": 0, "not_restated_due": []})

    def staged(self, results):
        """end_state on a done state with one accepted result per (stage, extra keys), in history order."""
        history = [{"action": f"a{i}", "stage": stage, "outcome": "done"} for i, (stage, _) in enumerate(results)]
        accepted = {f"a{i}": {"outcome": "done", "summary": "x", **extra} for i, (_, extra) in enumerate(results)}
        return self.fidelity.end_state({"status": "done", "history": history, "accepted": accepted})["unverified"]

    def test_a_deferred_item_whose_due_stage_never_restated_the_list_is_not_restated_never_open_or_settled(self):
        # SPEC (2026-10-26): hello gate run where release-verify settled R-1 in prose only, and restated no list.
        r1 = {"requirement": "R-1", "outcome": "the consumer copy prints the greeting", "owner": "release-verify",
              "due_stage": "release-verify"}
        found = self.staged([("product-acceptance", {"unverified": [r1]}), ("release-verify", {}), ("handoff", {})])
        self.assertEqual(found, {"entries": 0, "owners": [], "not_restated": 1, "not_restated_due": ["release-verify"]})

    def test_a_restated_list_is_the_data_settled_dropped_open_kept_and_an_item_due_at_a_skipped_stage_stays_open(self):
        r1 = {"requirement": "R-1", "outcome": "greeting", "owner": "release-verify", "due_stage": "release-verify"}
        r3 = {"requirement": "R-3", "outcome": "the click shows the result", "owner": "handoff", "due_stage": "handoff"}
        settled = self.staged([("product-acceptance", {"unverified": [r1]}), ("release-verify", {"unverified": []}), ("handoff", {})])
        self.assertEqual((settled["entries"], settled["not_restated"]), (0, 0), "[] once settled")
        moved = self.staged([("product-acceptance", {"unverified": [r1]}), ("release-verify", {"unverified": [r3]}),
                             ("handoff", {"unverified": [r3]})])
        self.assertEqual((moved["entries"], moved["not_restated"], moved["owners"]), (1, 0, ["handoff"]), "still open: fail")
        # inner-loop's edge case: an item due at a stage that never ran is carried to the handoff, so it is open and overdue.
        skipped = self.staged([("product-acceptance", {"unverified": [r1]}), ("handoff", {"unverified": [r1]})])
        self.assertEqual((skipped["entries"], skipped["not_restated"]), (1, 0))
        never_ran = self.staged([("product-acceptance", {"unverified": [r1]}), ("handoff", {})])
        self.assertEqual((never_ran["entries"], never_ran["not_restated"]), (1, 0), "its due stage never ran, so nothing settled it")

    def test_no_default_is_true_only_when_the_result_states_why_no_default_would_do(self):
        for awaiting, expected in (({"kind": "answer", "no_default": "No default would do: a person must grant it"}, True),
                                   ({"kind": "answer", "no_default": ""}, False), ({"kind": "answer", "no_default": "   "}, False),
                                   ({"kind": "answer"}, False), ({"kind": "present", "no_default": None}, False)):
            with self.subTest(awaiting=awaiting):
                state = self.end_state_of([("blocked", {"blocked_by": "access", "awaiting": awaiting})], status="blocked")
                self.assertEqual(state["awaiting"], {"kind": awaiting["kind"], "no_default": expected})
        self.assertIsNone(self.end_state_of([("blocked", {"blocked_by": "access"})], status="blocked")["awaiting"])

    def test_blocked_by_and_awaiting_are_read_from_the_last_accepted_result(self):
        state = self.end_state_of([("blocked", {"blocked_by": "first", "awaiting": {"kind": "a", "no_default": "x"}}), ("done", {})])
        self.assertEqual((state["blocked_by"], state["awaiting"]), (None, None))

    def test_an_answered_block_reads_as_no_block(self):
        # The engine is active again while its last history entry is still the blocked one (the block was answered): the
        # shared reader (metrics.blocked_detail, the one outcome_class's termination uses) reads nothing, so end_state does too.
        answered = self.end_state_of([("blocked", {"blocked_by": "user", "awaiting": {"kind": "answer", "no_default": "x"}})],
                                     status="active")
        self.assertEqual((answered["status"], answered["blocked_by"], answered["awaiting"]), ("active", None, None))

    def test_the_blocked_fields_come_from_the_one_shared_reader(self):
        self.assertFalse(hasattr(self.fidelity, "_blocked_reading"), "one reader: metrics.blocked_detail")
        seen = []

        def reader(state):
            seen.append(state)
            return {"blocked_by": "external", "awaiting_kind": "present", "awaiting_no_default": False}

        with mock.patch.object(self.fidelity.metrics, "blocked_detail", reader):
            state = self.end_state_of([("done", {})])
        self.assertEqual(len(seen), 1)
        self.assertEqual((state["blocked_by"], state["awaiting"]), ("external", {"kind": "present", "no_default": False}))
        with mock.patch.object(self.fidelity.metrics, "blocked_detail",
                               lambda state: {"blocked_by": None, "awaiting_kind": None, "awaiting_no_default": None}):
            self.assertIsNone(self.end_state_of([("blocked", {"blocked_by": "access"})], status="blocked")["awaiting"])

    def test_no_state_is_unmeasured_with_a_reason(self):
        block = self.fidelity.build(Path("."), None, None)
        self.assertIsNone(block["end_state"])
        self.assertIn("state", block["unmeasured"]["end_state"])


class WorkspaceFilesTest(unittest.TestCase):
    def test_the_three_workspace_files_are_the_names_the_engine_writes(self):
        source = (ENGINE / "shiploop_workspace.py").read_text()
        for constant, name in (("MANIFEST", "workspace.md"), ("RETURN_PLAN", "return-plan.md"), ("RETURN_RECEIPT", "return-receipt.md")):
            self.assertRegex(source, rf'(?m)^{constant} = "{re.escape(name)}"$')
        self.assertEqual(set(fidelity_module().WORKSPACE_FILES), {"workspace.md", "return-plan.md", "return-receipt.md"})


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.fidelity = fidelity_module()

    def test_the_block_names_its_schema_and_every_part_and_not_the_host(self):
        block = replay("r2-checkers-sonnet")["block"]
        self.assertEqual(block["schema"], "shiploop-e2e-fidelity/v1")
        # runrecord.hosts_used is the one reader of which hosts worked on a run (group G4's environment block records it).
        self.assertNotIn("hosts", block)
        self.assertNotIn("mixed_host", block)
        for part in ("evidence", "validation", "edits", "refusals", "end_state"):
            self.assertIn(part, block)
        self.assertGreater(block["tool_calls_seen"], 0)

    def test_a_part_that_raises_is_unmeasured_with_its_reason_and_the_other_parts_still_run(self):
        with mock.patch.object(self.fidelity, "validation", side_effect=RuntimeError("boom in validation")):
            block = self.fidelity.build(FIXTURES / "r1-battleship-sonnet", run_dir_of("r1-battleship-sonnet"), metrics.ToolLog(),
                                        engine_scripts=CURRENT_TABLE, exporter=EXPORTER)
        self.assertIsNone(block["validation"])
        self.assertIn("RuntimeError", block["unmeasured"]["validation"])
        self.assertIn("boom in validation", block["unmeasured"]["validation"])
        self.assertIsNotNone(block["evidence"])
        self.assertIsNotNone(block["end_state"])

    def test_every_known_gap_is_a_reason_string_and_no_part_is_zero_where_it_was_not_measured(self):
        block = self.fidelity.build(Path("."), None, None)
        reasons = {"evidence": "no history", "validation": "run directory", "end_state": "no status",
                   "edits": "no tool call", "refusals": "no tool call"}
        for part, word in reasons.items():
            self.assertIsNone(block[part], part)
            self.assertIn(word, block["unmeasured"][part], part)

    def test_the_block_is_json_and_a_regression_tripwire_on_its_size(self):
        # 60,000 characters is a tripwire at about 4 times the largest block of the saved runs (15 KB), not a budget: a block
        # that grows past it holds something it should not (packet text, a command).
        text = json.dumps(replay("r2-checkers-sonnet")["block"])
        json.loads(text)
        self.assertLess(len(text), 60_000)

    def test_lines_print_at_most_five_and_each_says_what_it_did_not_check(self):
        for alias in SAVED:
            with self.subTest(run=alias):
                lines = self.fidelity.lines(replay(alias)["block"])
                self.assertLessEqual(len(lines), 5)
                self.assertTrue(all(isinstance(line, str) and line for line in lines))
        lines = self.fidelity.lines(replay("r1-battleship-sonnet")["block"])
        joined = "\n".join(lines)
        self.assertIn("script 15, loop 7, file 1, note 12, sentence 0, skipped 2, unclassified 0 (records:", lines[0])
        self.assertTrue(lines[3].startswith("refusals (heuristic, no repeat flagged is not proof) 5, repeated 1: "), lines[3])
        self.assertIn("(records: verify 10, step-proof 0, lint ", lines[0])
        self.assertIn(", improve 8)", lines[0], "the precedence hides a review loop behind a script record; the records line shows it")
        self.assertIn("script-owned edits 1", joined)
        self.assertIn("no hit is not proof", joined)
        self.assertNotIn("lower bound", joined, "the report's cost note owns that phrase")
        self.assertIn("repeated 1", joined)

    def test_lines_of_a_block_with_unmeasured_parts_say_unmeasured_and_never_zero(self):
        lines = self.fidelity.lines(self.fidelity.build(Path("."), None, None))
        self.assertLessEqual(len(lines), 5)
        self.assertTrue(any("unmeasured" in line for line in lines))
        self.assertFalse(any(re.search(r"\b(?:edits|kills|refusals) 0\b", line) for line in lines), lines)

    def test_a_block_that_failed_to_build_prints_one_skipped_line(self):
        self.assertEqual(self.fidelity.lines({"schema": "x", "error": "RuntimeError: nope"}), ["skipped: RuntimeError: nope"])

    def test_safe_build_turns_any_exception_into_an_error_block(self):
        with mock.patch.object(self.fidelity, "build", side_effect=ValueError("bad state")):
            block = self.fidelity.safe_build(Path("."), None, None)
        self.assertEqual(block["error"], "ValueError: bad state")
        self.assertEqual(block["schema"], "shiploop-e2e-fidelity/v1")


def load_harness_tests():
    spec = importlib.util.spec_from_file_location("e2e_harness_tests", ROOT / "test" / "shiploop-e2e.test.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


HARNESS = load_harness_tests()


class FidelityThroughMainTest(HARNESS.PrintedCase):
    """run._main builds the block once, writes it to metrics.json only, prints at most five lines and never lets it change a verdict."""

    def setUp(self):
        super().setUp()
        HARNESS.isolate_git(self)
        self.fidelity = fidelity_module()

    def give_the_plugin_a_stage_table(self):
        """The fake plugin build holds a ShipLoop CLI file but no stage table; write the frozen one beside it, as an installed plugin has."""
        import shutil
        shutil.copy(CURRENT_TABLE / "shiploop_stage_spec.py", self.cli.parent / "shiploop_stage_spec.py")

    def test_the_wiring_hands_the_builder_the_tool_log_and_the_stage_table_of_the_run(self):
        # Review A4: a run_main that passed no ToolLog, or no scripts directory, still passed every test.
        self.give_the_plugin_a_stage_table()
        for host in ("claude", "codex"):
            # Codex installs the plugin into the run's own profile, which the fake host never does: the CLI is the build's.
            with self.subTest(host=host), mock.patch.object(HARNESS.run, "run_cli", return_value=self.cli):
                code, result, printed, written, out = self.written(host)
                block = written["fidelity"]
                self.assertGreater(block["tool_calls_seen"], 0)
                self.assertIsNotNone(block["edits"], block["unmeasured"])
                self.assertIsNotNone(block["refusals"], block["unmeasured"])
                self.assertNotIn("declared", block["unmeasured"], "the stage table beside the CLI was read")

    def test_without_a_stage_table_beside_the_cli_declared_is_unmeasured_and_the_rest_still_runs(self):
        code, result, printed, written, out = self.written("codex")
        self.assertIn("declared", written["fidelity"]["unmeasured"])
        self.assertIsNotNone(written["fidelity"]["edits"])

    def test_the_exporter_the_builder_and_the_run_report_load_come_from_one_helper(self):
        calls = []
        real = self.fidelity.load_exporter
        with mock.patch.object(self.fidelity, "load_exporter", side_effect=lambda path: calls.append(Path(path).name) or real(path)):
            self.give_the_plugin_a_stage_table()
            self.written("codex")
        self.assertIn("export.py", calls)
        self.assertGreaterEqual(calls.count("export.py"), 2, "fidelity.declared_checks and run.review_export both call it")

    def written(self, host="codex", mode="done", *extra):
        code, result, printed = self.invoke_printed(host, mode, *extra)
        out = Path(result["output"])
        return code, result, printed, json.loads((out / "metrics.json").read_text()), out

    def test_metrics_json_carries_the_block_and_result_json_does_not(self):
        for host in ("claude", "codex"):
            with self.subTest(host=host):
                code, result, printed, written, out = self.written(host)
                self.assertEqual(code, 0, result)
                self.assertEqual(written["fidelity"]["schema"], "shiploop-e2e-fidelity/v1")
                self.assertNotIn("fidelity", result["metrics"], "result.json keeps its explicit subset; metrics.json is the evidence")
                self.assertNotIn("fidelity", json.loads((out / "result.json").read_text()))

    def test_the_report_prints_at_most_five_fidelity_lines_after_the_metrics_lines(self):
        code, result, printed, written, out = self.written("codex")
        lines = [ln for ln in printed.splitlines() if ln.startswith("  fidelity")]
        self.assertTrue(1 <= len(lines) <= 5, printed)
        order = [ln.split()[0] for ln in printed.splitlines() if ln.startswith("  ")]
        self.assertGreater(order.index("fidelity"), max(i for i, name in enumerate(order) if name == "metrics"))

    def test_a_builder_failure_is_recorded_and_changes_neither_the_verdict_nor_the_exit_code_nor_the_baseline_row(self):
        _, clean_result, _, _, _ = self.written("codex")
        clean_row = self.last_row()
        self.baselines.unlink()
        with mock.patch.object(self.fidelity, "build", side_effect=RuntimeError("builder broke")):
            code, result, printed, written, out = self.written("codex")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["pass"], clean_result["pass"])
        self.assertEqual(written["fidelity"], {"schema": "shiploop-e2e-fidelity/v1", "error": "RuntimeError: builder broke"})
        self.assertIn("  fidelity  skipped: RuntimeError: builder broke", printed)
        row = self.last_row()
        for key in ("turns", "cost_usd", "sessions", "model_glue", "stages", "unmeasured"):
            self.assertEqual(row[key], clean_row[key], key)

    def test_the_baseline_row_has_no_fidelity_key(self):
        self.written("codex")
        self.assertNotIn("fidelity", self.last_row())

    def test_grade_only_adds_the_block_to_a_run_that_had_none(self):
        code, result, printed, written, out = self.written("codex")
        metrics_file = out / "metrics.json"
        old = json.loads(metrics_file.read_text())
        del old["fidelity"]
        metrics_file.write_text(json.dumps(old))
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            HARNESS.run.main(["--resume-run", str(out), "--grade-only", "--baseline", str(self.baselines),
                              "--plugin-dir", str(self.plugin)])
        self.assertEqual(json.loads(metrics_file.read_text())["fidelity"]["schema"], "shiploop-e2e-fidelity/v1")
        self.assertIn("  fidelity  ", printed.getvalue())
        self.assertNotIn("fidelity", json.loads((out / "result.json").read_text())["metrics"])

    def test_collect_without_a_tool_log_is_what_progress_calls_and_it_is_unchanged(self):
        code, result, printed, written, out = self.written("codex")
        again = metrics.collect(out, Path(result["shiploop"]["run_dir"]) if result["shiploop"].get("run_dir") else None)
        self.assertNotIn("fidelity", again)


if __name__ == "__main__":
    unittest.main()
