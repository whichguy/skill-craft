#!/usr/bin/env python3
"""Each producer packet names every key and value its stage's ``complete`` gate checks.

Why.  Two packet defects found in real runs were a member of a set the gate checks that the packet never named: #39, the
release-plan packet did not name the `suite` values of ``shiploop_test_loop.SUITES`` or the command keys ``ids`` and
``min_tests`` (fixed in 658b5b237e5c37904f5cdc01b898dc1e3e13ac87), and #32, the step-plan packet never named
``host_dependent``, which ``shiploop_test_loop.COMMAND_KEYS`` had gained (fixed in
ec2288f8f78569854a4764c135267087dd4f7492).  A static check of the packet text against the gates' sets flagged both at
their fixes' parents and neither at the fixes, with no model and nothing submitted (round 9 addendum, F36 and F37:
commit ab669aa72aeced8ff0ee8285fe6ec937a574a316, files docs/local-validation-journal.md and
docs/experiments/script-driver-probe-20261208/vocabulary/).  This suite is that check in the tiers, so a member later
added to a gate's set fails here until the packet names it.  How it was built and measured:
docs/packet-vocabulary-test-journal.md.

What it checks.  For each row of ``TABLE``, the members of a module-level set, read from the module when the suite
runs, each named in the packet its stage prints, in the row's form:

- ``QUOTED``: a whole token inside a `code span` or a "double-quoted span" on one line (the probe's rule N primary).
- ``KEY``: a JSON key, ``"member":``.  For the 13 rows whose object the packet shows whole as JSON, so a key the gate
  adds must be shown there too (the shape #6 lacked: d72cb2128e84f1bc3a7d7027758c634cea9362e6 added the mock's
  ``simulates`` and ``plays``, already named in backticks, to the template).  This rule was chosen after seeing #6's
  result.  It adds no finding at HEAD; on the other ten key-set rows it would add 25 (optional keys a minimal example
  row leaves out, and the open-row fields of gap G1), so they keep ``QUOTED``.
- ``PROSE``: a whole token anywhere, for the three value lists a packet gives as plain prose.

The packets.  One walk of the test-loop suite's own fixture (``TestLoopTests.drive_to``, synthetic results through the
real ``complete``); at each producer stage the first time it is reached, exactly what ``shiploop next`` does
(``navigator.dispatch``, command ``next``, with the CLI's own core module), then the full packet file it writes.
Measured at 87e3c430afc4821ea36883949f323d76f29629e1 against the probe's CLI walk (a fresh run and a ``shiploop next``
subprocess per stage, 109 s): same line counts at all 22 stages, differing only in random run and action ids and commit
hashes, no member verdict changed, in 8 s.  ``shiploop graph-dry-run --scenario delivery`` (0.5 s) renders another run
(another request, no knowledge files, loop contracts or test-layer rows): 776 differing lines beyond paths, and 63
member verdicts changed.

The table.  Generated once from the probe's ``evidence/map.json`` (its rule M: the sets each stage's validators
reference, after removing cross-stage registries, sets of stage names and shell words) and reviewed.  Every row the map
kept is here, checked or excluded with its rule.  The review changed three things, each marked "review":
``_FIELDS["open"]`` is checked at the nine open-item stages in place of ``_PLAN_OPEN`` (the plan's branch); plan's
``_FIELDS["evidenced"]`` and ``_FIELDS["probed"]`` are checked beside ``_PLAN_OPEN``; and ``concerns.OWNER_STAGES``,
which the map dropped as a set of stage names, is checked at plan, as the value set of ``concerns[].owner_stage``.

Exclusions follow the probe README's four rules (``R1`` to ``R4``); ``KNOWN_GAPS`` lists what the packets do not name
today.  The gaps are not fixed in the packet text: no run has shown that any of them costs something.

Not covered: Improve packets, send-back, retry and refusal packets, other delegation modes, fixtures with rows to
prefill, validate-existing (this fixture's walk never stops there), and vocabulary that is not a module-level set
(inline literal tuples, regexes, messages built at run time).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import re
import sys
import types
import unittest
from dataclasses import dataclass
from importlib.machinery import SourceFileLoader
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/shiploop/scripts"
sys.path.insert(0, str(ROOT / "test"))
import state_home  # noqa: E402

state_home.isolate()
os.environ["SHIPLOOP_PROGRESS"] = "off"  # as test/run_suites.py sets it for every suite
sys.path.insert(0, str(SCRIPTS))
import shiploop_navigator as nav  # noqa: E402
import shiploop_stage_spec as stage_spec  # noqa: E402

QUOTED, KEY, PROSE = "quoted", "key", "prose"

# The probe README's four exclusion rules ("What a tier test would need").
R1 = ("R1 another stage's branch of the shared assumptions validator: these stages record only the open items they "
      "leave, and only plan's open rows take due_item (shiploop_assumptions.canonical)")
R2 = "R2 a status the script writes for the commands it runs (test_loop.verify, step_proof); the model never writes it"
R3 = ("R3 an optional key of the command normaliser this stage shares with step-plan; it acts on step-level commands "
      "(minimum: the per-step iteration; criteria: step-plan coverage; target: the base run; host_dependent: "
      "system-test's default-suite drift; min_tests: a floor the stage's rows are valid without)")
R4 = ("R4 a prefilled restatement: handoff's template copies product-acceptance's rows verbatim, so the keys arrive "
      "with the rows")

# What the packets do not name today (round 9 addendum, F37).  Listed, not fixed: no measured outcome moves yet.
GAP_SOURCE = ("docs/local-validation-journal.md, Round 9 addendum (commit ab669aa72aeced8ff0ee8285fe6ec937a574a316); "
              "docs/packet-vocabulary-test-journal.md")
KNOWN_GAPS = {
    "G1": "an open item's row fields are not shown: the Result template has no open row (\"assumptions\": [] or no "
          "assumptions key), and only the gate's refusal quotes the shape (shiploop_assumptions._SHAPE)",
    "G2": "test: the disposition value \"open\" is never quoted",
    "G3": "test-strategy: targets[].keeps_state's value \"yes\" is never shown; the template shows \"no\"",
    "G4": "plan: concerns[].owner_stage shows \"step-plan\" only, of six allowed values",
}


@dataclass(frozen=True)
class Row:
    """One set a stage's gate checks: ``module.name`` (``[item]`` for a dict value), its form, and what it leaves
    out."""

    stage: str
    module: str
    name: str
    form: Optional[str] = QUOTED        # None: the whole row is excluded, by ``why``
    item: Optional[str] = None
    exclude: Tuple[str, ...] = ()       # members left out, by ``why``
    why: str = ""
    gaps: Tuple[str, ...] = ()          # members the packet does not name today, a ``KNOWN_GAPS`` entry
    gap: str = ""
    note: str = ""

    @property
    def label(self) -> str:
        return f"{self.module}.{self.name}" + (f"[{self.item!r}]" if self.item is not None else "")


def _open_item_rows(stage: str, *, open_form: str = QUOTED, open_gaps: Tuple[str, ...] = (),
                    disposition_gaps: Tuple[str, ...] = ()) -> List[Row]:
    """The assumptions rows of an open-item stage (``shiploop_assumptions.OPEN_ITEM_STAGES``)."""
    gap_of = "G2" if disposition_gaps else ""
    return [
        Row(stage, "shiploop_assumptions", "DISPOSITIONS", exclude=("evidenced", "probed"), why=R1,
            gaps=disposition_gaps, gap=gap_of),
        Row(stage, "shiploop_assumptions", "_FIELDS", exclude=("evidenced", "probed"), why=R1,
            gaps=disposition_gaps, gap=gap_of, note="its keys repeat DISPOSITIONS"),
        Row(stage, "shiploop_assumptions", "_PLAN_OPEN", form=None, why=R1),
        Row(stage, "shiploop_assumptions", "_FIELDS", item="open", form=open_form, gaps=open_gaps,
            gap="G1" if open_gaps else "",
            note="review: the open-row fields this stage's branch requires, in place of the plan's _PLAN_OPEN"),
    ]


TABLE: Tuple[Row, ...] = (
    *_open_item_rows("test-strategy", open_gaps=("settle",)),
    Row("test-strategy", "shiploop_test_layers", "BUILD_LAYERS"),
    Row("test-strategy", "shiploop_test_layers", "LAYERS", form=PROSE,
        note="the packet lists \"(unit, component, e2e)\""),
    Row("test-strategy", "shiploop_test_layers", "ROW_TEMPLATE", form=KEY),
    Row("test-strategy", "shiploop_test_layers", "STATUSES"),
    Row("test-strategy", "shiploop_test_layers", "TARGET_TEMPLATE", form=KEY),
    Row("test-strategy", "shiploop_test_layers", "YES_NO", gaps=("yes",), gap="G3"),

    Row("plan", "shiploop_assumptions", "DISPOSITIONS"),
    Row("plan", "shiploop_assumptions", "_FIELDS", note="its keys repeat DISPOSITIONS"),
    Row("plan", "shiploop_assumptions", "_PLAN_OPEN", form=KEY),
    Row("plan", "shiploop_assumptions", "_FIELDS", item="evidenced", form=KEY,
        note="review: the fields of an evidenced row"),
    Row("plan", "shiploop_assumptions", "_FIELDS", item="probed", form=KEY, note="review: the fields of a probed row"),
    Row("plan", "shiploop_concerns", "CONCERN_IDS", form=PROSE, note="the packet lists the ids as a bare comma list"),
    Row("plan", "shiploop_concerns", "OWNER_STAGES",
        gaps=("document", "operations", "release-plan", "system-test-author", "test"), gap="G4",
        note="review: the map dropped it as a set of stage names (X2); it is concerns[].owner_stage's value set"),
    Row("plan", "shiploop_navigator", "WORK_ITEM_SLICES"),

    Row("step-plan", "shiploop_expectations", "EXISTING_STATES"),
    Row("step-plan", "shiploop_expectations", "KEYS", form=KEY),
    Row("step-plan", "shiploop_expectations", "NEW_STATES"),
    Row("step-plan", "shiploop_expectations", "SKILL_KEYS"),
    Row("step-plan", "shiploop_expectations", "SKILL_STAGES", form=PROSE,
        note="the packet lists \"implement (default), test, document, improve\""),
    Row("step-plan", "shiploop_expectations", "STATES"),
    Row("step-plan", "shiploop_test_layers", "CONFIRMS"),
    Row("step-plan", "shiploop_test_loop", "COMMAND_KEYS"),
    Row("step-plan", "shiploop_test_loop", "SUITES"),

    *_open_item_rows("test-spec", open_form=KEY),
    Row("test-spec", "shiploop_expectations", "CASE_PLACEHOLDERS", form=KEY),
    Row("test-spec", "shiploop_expectations", "MOCK_KEYS", form=KEY),
    Row("test-spec", "shiploop_expectations", "TEST_CASE_KEYS", form=KEY),

    Row("implement", "shiploop_test_loop", "PASSING", form=None, why=R2),

    *_open_item_rows("test", open_gaps=("settle",), disposition_gaps=("open",)),

    *_open_item_rows("document", open_form=KEY),
    Row("document", "shiploop_navigator", "KNOWLEDGE_RECORD"),

    *_open_item_rows("reflect-and-revise", open_form=KEY),
    Row("reflect-and-revise", "shiploop_navigator", "_SKILL_DECISIONS"),

    *_open_item_rows("system-test-author"),
    Row("system-test-author", "shiploop_test_loop", "COMMAND_KEYS",
        exclude=("criteria", "min_tests", "minimum", "target"), why=R3),
    Row("system-test-author", "shiploop_test_loop", "SUITES"),

    *_open_item_rows("system-test", open_gaps=("reason", "settle")),
    Row("system-test", "shiploop_test_loop", "PASSING", form=None, why=R2),

    Row("product-acceptance", "shiploop_unverified", "FIELDS", form=KEY),

    *_open_item_rows("release-plan", open_gaps=("reason", "settle")),
    Row("release-plan", "shiploop_test_loop", "COMMAND_KEYS",
        exclude=("criteria", "host_dependent", "minimum", "target"), why=R3),
    Row("release-plan", "shiploop_test_loop", "SUITES"),

    # due_stage here was found by the review's _FIELDS["open"] row: the probe's _PLAN_OPEN row lacks it.
    *_open_item_rows("release-verify", open_gaps=("due_stage", "reason")),
    Row("release-verify", "shiploop_test_loop", "PASSING", form=None, why=R2),

    Row("handoff", "shiploop_unverified", "FIELDS", form=None, why=R4),
)

_CODE_SPAN = re.compile(r"`([^`\n]+)`")
_QUOTE_SPAN = re.compile(r'"([^"\n]*)"')
_EDGE = r"A-Za-z0-9_.\-"


def named(text: str, member: str, form: str) -> bool:
    """Whether ``text`` names ``member`` in ``form`` (``QUOTED``, ``KEY`` or ``PROSE``)."""
    if form == KEY:
        return re.search('"' + re.escape(member) + r'"\s*:', text) is not None
    token = re.compile(r"(?<![" + _EDGE + r"])" + re.escape(member) + r"(?![" + _EDGE + r"])")
    if form == PROSE:
        return token.search(text) is not None
    return (any(token.search(span) for span in _CODE_SPAN.findall(text))
            or any(token.search(span) for line in text.splitlines() for span in _QUOTE_SPAN.findall(line)))


def members(row: Row) -> List[str]:
    """The set's members as the module holds them now (a dict's keys); raises when it is not a set of strings."""
    value = getattr(importlib.import_module(row.module), row.name)
    if row.item is not None:
        value = value[row.item]
    if isinstance(value, dict):
        value = list(value)
    if not isinstance(value, (tuple, list, set, frozenset)) or not value \
            or not all(isinstance(member, str) for member in value):
        raise TypeError(f"{row.label} is not a nonempty set of strings")
    return sorted(set(value))


def unnamed(row: Row, packet: str) -> List[str]:
    """The row's checked members (every member but its exclusions) that ``packet`` does not name in the row's form."""
    if row.form is None:
        return []
    return [member for member in members(row) if member not in row.exclude and not named(packet, member, row.form)]


def _load(name: str, path: Path):
    """A module from a file, as shiploop-step-edges borrows the test-loop suite's driver."""
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def render_packets() -> Dict[str, str]:
    """{stage: the full packet file ``shiploop next`` writes when the walk first reaches that producer stage}."""
    loop = _load("packet_vocabulary_test_loop", ROOT / "test/shiploop-test-loop.test.py")
    core = _load("packet_vocabulary_cli_core", SCRIPTS / "shiploop")  # the module the CLI passes as ``core``
    case = loop.TestLoopTests("runTest")
    packets: Dict[str, str] = {}

    def first_packet(state) -> None:
        stage = nav.current_stage(state)
        if stage not in packets:
            nav.dispatch(core, case.run_dir, state, types.SimpleNamespace(command="next", full=False))
            packets[stage] = nav.packet_path(case.run_dir, state).read_text(encoding="utf-8")

    output = io.StringIO()
    case.setUp()
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            case.start()
            case.drive_to("handoff", each=first_packet)
            first_packet(case.state())
    except Exception as exc:
        raise AssertionError("the walk stopped; its output:\n" + output.getvalue()[-4000:]) from exc
    finally:
        case.doCleanups()
    return packets


class PacketVocabularyTests(unittest.TestCase):
    packets: Dict[str, str] = {}

    @classmethod
    def setUpClass(cls) -> None:
        cls.packets = render_packets()

    def test_the_walk_prints_a_packet_at_every_stage_in_the_table(self) -> None:
        self.assertEqual(sorted({row.stage for row in TABLE} - set(self.packets)), [])

    def test_every_checked_member_is_named_in_its_stage_packet(self) -> None:
        """A key or value the gate checks that the packet never names fails here (#39, #32)."""
        problems = []
        for row in TABLE:
            for member in sorted(set(unnamed(row, self.packets.get(row.stage, ""))) - set(row.gaps)):
                problems.append(f"- {row.stage}: `{member}` of {row.label} ({row.form} form)")
        if problems:
            self.fail("\n".join([
                "These members of a set the stage's gate checks are not named in that stage's packet:", *problems,
                "Name each in the packet (shiploop_prompts.py): in backticks or double quotes, or as a JSON key in "
                "the Result template for a key-form row.  If the model never writes it, give its row an exclusion "
                "with one of the rules R1-R4 in this file; if it is a gap to keep for now, list it in KNOWN_GAPS with "
                "its evidence, as in " + GAP_SOURCE + "."]))

    def test_every_known_gap_is_still_a_gap(self) -> None:
        """A known gap the packet now names is taken off the list, so the list stays what the packets lack."""
        closed = []
        for row in TABLE:
            missing = set(unnamed(row, self.packets.get(row.stage, "")))
            closed += [f"- {row.stage}: `{member}` of {row.label} ({row.gap})"
                       for member in row.gaps if member not in missing]
        if closed:
            self.fail("These known gaps are named now; remove them from the row's gaps, and say so beside the gap's "
                      "evidence (" + GAP_SOURCE + "):\n" + "\n".join(closed))


class TableTests(unittest.TestCase):
    """The table against the code, without a walk."""

    def test_each_row_names_a_set_of_strings_and_its_exclusions_and_gaps_are_members(self) -> None:
        for row in TABLE:
            with self.subTest(row=f"{row.stage} {row.label}"):
                found = members(row)
                self.assertIn(row.form, (QUOTED, KEY, PROSE, None))
                self.assertLessEqual(set(row.exclude) | set(row.gaps), set(found))
                self.assertFalse(set(row.exclude) & set(row.gaps))
                self.assertEqual(bool(row.exclude) or row.form is None, bool(row.why))
                self.assertEqual(bool(row.gaps), row.gap in KNOWN_GAPS)
                self.assertTrue(row.form is not None or not row.gaps)

    def test_rows_are_unique_and_name_producer_stages(self) -> None:
        keys = [(row.stage, row.label) for row in TABLE]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertLessEqual({row.stage for row in TABLE},
                             {*stage_spec.PRELUDE, *stage_spec.INNER, *stage_spec.OUTER})

    def test_the_named_rule_reads_spans_tokens_and_keys(self) -> None:
        text = 'Use `suite: focused` or "regression".\n{"mock": {"simulates": "x"}}\nlayers (unit, e2e)\ncheck.sh'
        self.assertTrue(named(text, "focused", QUOTED))
        self.assertTrue(named(text, "regression", QUOTED))
        self.assertFalse(named(text, "e2e", QUOTED))
        self.assertTrue(named(text, "e2e", PROSE))
        self.assertFalse(named(text, "check", PROSE))  # a token inside check.sh is not the member
        self.assertTrue(named(text, "simulates", KEY))
        self.assertFalse(named(text, "regression", KEY))


if __name__ == "__main__":
    unittest.main()
