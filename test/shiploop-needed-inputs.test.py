#!/usr/bin/env python3
"""Inputs only the user can supply, listed at discovery and asked for there, once (docs/shiploop-needed-inputs-journal.md).

Discovery's done result carries ``needed_inputs``: one row per input the request depends on that this run cannot make
(an API key, an account, a sign-in, a licence, a device, a file or data only its owner holds), ``[]`` when it depends on
none.  A row says what the input is, which sentences of RUN/request.md depend on it and where it already is, by name
only, or ``none``.  A row found nowhere also says where the run looked and what cannot be built or shown working without
it, and is settled one of two ways: the request says what to do without it (``request_says``), or the user was asked and
replied (``user_reply``).  Otherwise ShipLoop refuses the done result, and the refusal's first sentence tells the model to
ask the user now, once, for every such input together.  Every later packet prints the settled list when it has rows, and
is unchanged when it has none.

Every route test drives the real CLI through the helpers of the callback-contract suite, as the defaults suite does: it
submits what the packet or the refusal printed, follows the exit the refusal names, and requires the same gate to accept
it.  The later-packet tests render real packets with the navigator's own renderer.
"""
from __future__ import annotations

import importlib
import importlib.util
import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path

import state_home

state_home.isolate()

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("shiploop_callback_contract",
                                               ROOT / "test" / "shiploop-callback-contract.test.py")
contract = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = contract
_SPEC.loader.exec_module(contract)
nav, store = contract.nav, contract.store

import shiploop_prompts as prompts  # noqa: E402
import shiploop_reference as run_reference  # noqa: E402
import shiploop_stage_spec as stage_spec  # noqa: E402

# Three sentences: S1 and S2 depend on two outside providers' keys; S3 says what to do without one.
PROMPT = ("Build a command-line tool that asks two model providers the same question. Show it working once against "
          "each provider's real service. If a provider's key cannot be found, test that provider against a mock and "
          "say so.")
FOUND = {"input": "An API key for the first model provider", "needed_by": ["S1", "S2"],
         "found": "the environment variable named ALPHA_API_KEY (its name only)"}
SECOND = {"input": "An API key for the second model provider", "needed_by": ["S2"], "found": "none",
          "looked": "environment variable names, the platform's credential bindings and the signed-in command-line tools",
          "without": "the check of S2 against the second provider's real service"}
SIGN_IN = {"input": "A sign-in to the second provider's console", "needed_by": ["S2"], "found": "none",
           "looked": "the signed-in command-line tools and the browser profiles on this machine",
           "without": "creating a key for the second provider"}
REPLY = "I have no key for the second provider and no sign-in to its console; go on without them."
STEPS = ["An API key for the second model provider: create one in the provider's console under API keys, then set it "
         "as the environment variable BETA_API_KEY for this run (never in a reply); or answer: go on without it.",
         "A sign-in to the second provider's console: sign in with the provider's command-line tool; or answer: go on "
         "without it."]
ASK = {"outcome": "blocked", "headline": "Waiting on the user for two inputs.",
       "summary": "S2 needs the second provider's real service, and its key and console sign-in are found nowhere.",
       "evidence_refs": [],
       "awaiting": {"kind": "present", "steps": STEPS,
                    "report": "The name each input is now under, or: go on without it.",
                    "no_default": "S2: Show it working once against each provider's real service."}}
BLOCK_HEAD = "Inputs from outside this run, settled at discovery:"
BLOCK_TAIL = ("Use a found input by its name, never its value. A check that needs an input not supplied is an open item "
              "for the user: do not ask for it again.")


def module():
    """The module under test, imported on use so a missing module fails the test that needs it and not the file."""
    return importlib.import_module("shiploop_needed_inputs")


def flat(text: str) -> str:
    return " ".join(text.split())


def template_of(head: str) -> dict:
    return store.loads(contract.full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])


def first_line(refusal: str) -> str:
    """The first line of the refusal the CLI printed, without its prefix: what a host that keeps one line passes on."""
    line = next(row for row in refusal.splitlines() if row.startswith("ShipLoop navigator: "))
    return line.removeprefix("ShipLoop navigator: ")


class NeededInputsCase(contract.RealCliCase):
    """A run of the three-sentence request, at discovery or past it."""

    def at_discovery(self) -> tuple[Path, str]:
        return self.new_run("discovery", prompt=PROMPT)

    def block(self, head: str, rows: object) -> dict:
        """The printed done template filled minimally, with these rows as its needed_inputs."""
        return dict(self.fill_done(head), needed_inputs=rows)

    def without_list(self, head: str) -> dict:
        return {key: value for key, value in self.fill_done(head).items() if key != "needed_inputs"}


class ShapeTests(unittest.TestCase):
    def test_the_field_its_stage_and_its_template_row(self) -> None:
        found = module()
        self.assertEqual(found.FIELD, "needed_inputs")
        self.assertEqual(set(found.STAGES), {"discovery"})
        self.assertEqual(set(found.TEMPLATE_ROW), {"input", "needed_by", "found"})
        self.assertIsInstance(found.TEMPLATE_ROW["needed_by"], list)
        self.assertIn(found.FIELD, nav._DONE_ONLY_FIELDS)
        self.assertIn(found.FIELD, nav._RESULT_KEYS)

    def test_the_stored_shape_is_loose_and_a_non_list_is_refused(self) -> None:
        found = module()
        self.assertEqual(found.canonical([{"input": " a key ", "needed_by": [" S1 "], "anything": "x"}]),
                         [{"input": "a key", "needed_by": ["S1"], "anything": "x"}])
        self.assertEqual(found.canonical([]), [])
        for bad in ("a key", {"input": "a key"}, [["a key"]], [{"input": 3}], [{"needed_by": [3]}]):
            with self.subTest(bad=bad), self.assertRaises(found.NeededInputsError):
                found.canonical(bad)


class GateTests(NeededInputsCase):
    def test_a_done_discovery_result_without_the_list_is_refused_and_the_refusal_holds_the_shape(self) -> None:
        run, head = self.at_discovery()
        command, path, _action = contract.printed_callback(head)
        contract.write_block(path, self.without_list(head))
        refusal = flat(self.refused(command, run))
        self.assertIn("a done discovery result lists needed_inputs", refusal)
        self.assertIn(flat(module().SHAPE), refusal)
        self.assertIn("[] when it depends on none", refusal)

    def test_the_empty_list_is_accepted(self) -> None:
        run, head = self.at_discovery()
        command, path, action = contract.printed_callback(head)
        contract.write_block(path, self.block(head, []))
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["needed_inputs"], [])
        self.assertEqual(nav.current_stage(self.state(run)), "research")

    def test_a_found_row_is_accepted_and_each_fault_is_refused_naming_it(self) -> None:
        run, head = self.at_discovery()
        command, path, action = contract.printed_callback(head)
        template_row = deepcopy(module().TEMPLATE_ROW)
        named = 'needed_inputs row "An API key for the first model provider"'
        faults = (
            ("the template row copied", [template_row], "needed_inputs[0]: input still holds the template placeholder"),
            ("found left as the template's", [dict(FOUND, found=template_row["found"])],
             named + ": found still holds the template placeholder"),
            ("needed_by left as the template's", [dict(FOUND, needed_by=template_row["needed_by"])],
             named + ": needed_by still holds the template placeholder"),
            ("a blank input", [dict(FOUND, input="  ")], "needed_inputs[0]: input is empty"),
            ("an empty needed_by", [dict(FOUND, needed_by=[])], named + ": needed_by must be a nonempty list"),
            ("a needed_by that is no request sentence", [dict(FOUND, needed_by=["S1", "S9"])],
             named + ": needed_by 'S9' is not a sentence of the request (S1..S3, RUN/request.md)"),
            ("a needed_by that is no sentence id", [dict(FOUND, needed_by=["the second sentence"])],
             named + ": needed_by 'the second sentence' is not a sentence of the request"),
            ("a blank found", [dict(FOUND, found=" ")], named + ": found is empty"),
            ("an unknown key", [dict(FOUND, id="N1")], named + " has the unknown id"),
            ("a missing found", [{key: value for key, value in FOUND.items() if key != "found"}], named + " lacks found"),
            ("not a list", FOUND, "needed_inputs must be a list"),
            ("a row that is not an object", ["An API key"], "needed_inputs[0] must be an object"),
            ("a found row with the fields of a row found nowhere", [dict(FOUND, looked="the environment")],
             named + " is found, so it carries no looked"),
        )
        for label, rows, fragment in faults:
            with self.subTest(label):
                contract.write_block(path, self.block(head, rows))
                self.assertIn(fragment, flat(self.refused(command, run)))
        contract.write_block(path, self.block(head, [FOUND]))
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["needed_inputs"], [FOUND])

    def test_a_row_found_nowhere_without_looked_or_without_is_refused(self) -> None:
        run, head = self.at_discovery()
        command, path, _action = contract.printed_callback(head)
        settled = dict(SECOND, request_says="S3")
        for missing in ("looked", "without"):
            with self.subTest(missing=missing):
                row = {key: value for key, value in settled.items() if key != missing}
                contract.write_block(path, self.block(head, [row]))
                refusal = flat(self.refused(command, run))
                self.assertIn('needed_inputs row "An API key for the second model provider" is found nowhere '
                              '(found: none) and lacks ' + missing, refusal)

    def test_two_unsettled_rows_are_refused_once_with_the_ask_first_and_the_ask_it_names_is_accepted(self) -> None:
        run, head = self.at_discovery()
        command, path, _action = contract.printed_callback(head)
        contract.write_block(path, self.block(head, [FOUND, SECOND, SIGN_IN]))
        refusal = self.refused(command, run)
        first = first_line(refusal).split(". ", 1)[0]
        # The first sentence carries the instruction: one host passes on only a refusal's first line.
        self.assertTrue(first.startswith("Ask the user now for "), first)
        for row in (SECOND, SIGN_IN):
            self.assertIn(row["input"], first)
        self.assertNotIn(FOUND["input"], first)          # a found row is not asked for
        self.assertEqual(flat(refusal).count("Ask the user now for "), 1)   # one refusal for both rows
        self.assertIn('"kind": "present"', refusal)
        self.assertIn("with no needed_inputs key", refusal)
        self.assertIn("name that sentence in the row's request_says instead", flat(refusal))
        # Follow it: the blocked result the refusal prints, its placeholders written, is accepted as it stands.
        printed = json.loads(flat(refusal).split("with no needed_inputs key: ", 1)[1].split(". If the request", 1)[0])
        self.assertEqual(set(printed), {"outcome", "summary", "awaiting"})
        self.assertEqual(set(printed["awaiting"]), {"kind", "steps", "report", "no_default"})
        filled = dict(printed, summary=ASK["summary"],
                      awaiting=dict(printed["awaiting"], steps=STEPS, report=ASK["awaiting"]["report"],
                                    no_default=ASK["awaiting"]["no_default"]))
        contract.write_block(path, filled)
        self.accepted(command)
        self.assertEqual(self.state(run)["status"], "blocked")

    def test_a_row_the_request_settles_is_accepted_and_one_naming_no_sentence_is_refused(self) -> None:
        run, head = self.at_discovery()
        command, path, action = contract.printed_callback(head)
        contract.write_block(path, self.block(head, [FOUND, dict(SECOND, request_says="S7")]))
        self.assertIn('needed_inputs row "An API key for the second model provider": request_says \'S7\' is not a '
                      'sentence of the request (S1..S3, RUN/request.md)', flat(self.refused(command, run)))
        contract.write_block(path, self.block(head, [FOUND, dict(SECOND, request_says="S3", user_reply="go on")]))
        self.assertIn("has both request_says and user_reply", flat(self.refused(command, run)))
        rows = [FOUND, dict(SECOND, request_says="S3")]
        contract.write_block(path, self.block(head, rows))
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["needed_inputs"], rows)

    def test_the_whole_ask_path_on_a_real_run(self) -> None:
        run, head = self.at_discovery()
        command, path, blocked = contract.printed_callback(head)
        # Discovery asks: a blocked result with a present wait is accepted, and the terminal packet prints the steps.
        contract.write_block(path, dict(ASK, evidence_refs=[str(self.evidence)]))
        out = contract.full_packet_text(self.accepted(command))
        self.assertEqual(self.state(run)["status"], "blocked")
        self.assertIn("Steps for the user:", out)
        for step in STEPS:
            self.assertIn(step, out)
        # The user's reply is saved by the real resume route, and discovery's next packet quotes it.
        resumed = self.cli("resume", "--run-dir", str(run), "--observed", REPLY)
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        self.assertEqual(store.read_record(run / nav.decision_path(blocked))["reply"], REPLY)
        packet = contract.full_packet_text(resumed.stdout)
        self.assertIn("ShipLoop navigator | discovery | ", packet)
        self.assertIn("  Reply: " + REPLY, packet)
        command, path, action = contract.printed_callback(resumed.stdout)
        self.assertNotEqual(action, blocked)
        # With the reply on record, a row found nowhere that leaves the reply out is told to carry it, not to ask again.
        contract.write_block(path, self.block(resumed.stdout, [FOUND, SECOND]))
        refusal = flat(self.refused(command, run))
        self.assertIn("user_reply", first_line(self.refused(command, run)).split(". ", 1)[0])
        self.assertIn(nav.decision_path(blocked), refusal)
        self.assertNotIn("the user has not been asked", refusal)
        # A done result with the rows found nowhere settled by the user's words is accepted, and the run goes on.
        rows = [FOUND, dict(SECOND, user_reply=REPLY), dict(SIGN_IN, user_reply="go on without them")]
        contract.write_block(path, self.block(resumed.stdout, rows))
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["needed_inputs"], rows)
        self.assertEqual((self.state(run)["status"], nav.current_stage(self.state(run))), ("active", "research"))
        # The same result in a run with no reply on record is refused.
        other, head = self.at_discovery()
        command, path, _action = contract.printed_callback(head)
        contract.write_block(path, self.block(head, rows))
        self.assertIn('needed_inputs row "An API key for the second model provider" has user_reply, but no reply from '
                      'the user is on record for discovery: ask first (a blocked result with awaiting), or remove '
                      'user_reply.', flat(self.refused(command, other)))

    def test_a_blocked_discovery_result_that_carries_the_list_is_refused_by_the_done_only_rule(self) -> None:
        run, head = self.at_discovery()
        command, path, _action = contract.printed_callback(head)
        contract.write_block(path, dict(ASK, evidence_refs=[str(self.evidence)], needed_inputs=[SECOND]))
        refusal = flat(self.refused(command, run))
        self.assertIn("a blocked result does not carry needed_inputs", refusal)
        contract.write_block(path, dict(ASK, evidence_refs=[str(self.evidence)]))
        self.accepted(command)

    def test_the_list_belongs_to_a_done_discovery_result_only(self) -> None:
        run, head = self.new_run("research", prompt=PROMPT)
        command, path, _action = contract.printed_callback(head)
        contract.write_block(path, dict(self.fill_done(head), needed_inputs=[]))
        self.assertIn("needed_inputs is allowed only on a done discovery result", flat(self.refused(command, run)))


class LaterPacketTests(NeededInputsCase):
    """The stages after discovery print the settled list above the result template; with no rows they print nothing new."""

    ROWS = [FOUND, dict(SECOND, request_says="S3"), dict(SIGN_IN, user_reply="go on without them")]
    LINES = [BLOCK_HEAD,
             "  - An API key for the first model provider: found: the environment variable named ALPHA_API_KEY (its "
             "name only)",
             "  - An API key for the second model provider: not supplied; the request says what to do without it (S3)",
             "  - A sign-in to the second provider's console: not supplied; the user: \"go on without them\"",
             BLOCK_TAIL]

    def walk(self, rows: list) -> tuple[Path, str, list[tuple[str, dict]]]:
        """One run whose discovery result holds ``rows``: the CLI's research packet, then every producer state after
        discovery, positioned with the pure navigator as the callback-contract suite's ``new_run`` positions a run."""
        run, head = self.new_run("research", prompt=PROMPT, results={"discovery": {"needed_inputs": rows}})
        state, repo, seen = self.state(run), self.repo_of(run), []
        while state["status"] == "active":
            stage = nav.current_stage(state)
            seen.append((stage, deepcopy(state)))
            action = nav.current_action(state)["id"]
            if stage == "implement":
                (repo / "built.txt").write_text("hello\n")   # the work the stage's step did
            if stage == "release-verify":
                writes, _refusal = contract.test_loop.verify(run, state, "", action, "release-verify")
                for relative, text in writes.items():
                    (run / relative).parent.mkdir(parents=True, exist_ok=True)
                    (run / relative).write_text(text, encoding="utf-8")
            state = nav.apply(state, action, {**contract.DONE, **contract.RESULTS.get(stage, {})})
            if state.get("active_improve") is not None:
                state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
        return run, head, seen

    @staticmethod
    def discovery_action(state: dict) -> str:
        return next(row["action"] for row in state["history"] if row["stage"] == "discovery" and row["outcome"] == "done")

    def test_every_stage_after_discovery_prints_the_rows_above_the_result_template(self) -> None:
        run, head, seen = self.walk(self.ROWS)
        self.assertEqual([stage for stage, _state in seen], list(stage_spec.STAGES[2:]))
        block = "\n".join(self.LINES)
        self.assertIn(block + "\nResult template:", contract.full_packet_text(head))   # the packet the CLI printed
        for stage, state in seen:
            with self.subTest(stage=stage):
                packet = nav.render(None, run, state)
                self.assertEqual(packet.count(BLOCK_HEAD), 1)
                self.assertIn(block + "\nResult template:", packet)

    def test_with_an_empty_or_absent_list_every_later_packet_is_byte_identical(self) -> None:
        # The comparison is the same render with the field removed from the accepted discovery result: the packets of
        # a run whose discovery recorded no list (every run before this change) are what a run with [] must print.
        run, _head, seen = self.walk([])
        for stage, state in seen:
            with self.subTest(stage=stage):
                empty = nav.render(None, run, state)
                absent = deepcopy(state)
                del absent["accepted"][self.discovery_action(absent)]["needed_inputs"]
                self.assertEqual(empty, nav.render(None, run, absent))
                self.assertNotIn(BLOCK_HEAD, empty)

    def test_discovery_does_not_print_the_block_and_intake_has_no_list_to_print(self) -> None:
        for stage in ("intake", "discovery"):
            with self.subTest(stage=stage):
                _run, head = self.new_run(stage, prompt=PROMPT)
                self.assertNotIn(BLOCK_HEAD, contract.full_packet_text(head))


class DiscoveryPacketTests(NeededInputsCase):
    DUTY = ("Then set what the request depends on against that stock. List in `needed_inputs` every input the request "
            "depends on that this run cannot make: an API key, an account, a sign-in, a licence, a device, a file or "
            "data only its owner holds (`[]` when it depends on none). Per row: `input`, `needed_by` (the S<n> of "
            "RUN/request.md that depend on it) and `found`: where it already is, or how this run can get it under "
            "authority it already has, by name only; `none` when it is nowhere, then also `looked` and `without`. An "
            "input found nowhere is settled in one of two ways: the request says what to do without it "
            "(`request_says`), or you ask the user for it now. Ask once, for all of them together: report blocked with "
            "`awaiting` of kind `present`, one step per input (what it is, where to get or create it, where to put it "
            "so this run finds it by name, never in a reply; or to answer \"go on without it\"). After the reply, an "
            "input the user supplied is a found row; one they did not supply stays `none` with `user_reply` (their "
            "words about it).")
    GATE_WORDS = ("a missing needed_inputs list, a row that is incomplete or still holds a template placeholder, a "
                  "needed_by or request_says that names no sentence of RUN/request.md, or an input found nowhere that "
                  "neither the request nor the user's reply settles")
    DONE_WHEN = ("every input the request depends on that this run cannot make is in `needed_inputs`: found by name, or "
                 "settled by the request or by the user's reply")
    RULE = ("report blocked only when nothing can proceed without a person (discovery also asks for an input only the "
            "user can supply).")

    def test_the_packet_holds_the_duty_the_template_row_the_shape_line_and_the_gate_words(self) -> None:
        _run, head = self.at_discovery()
        packet = contract.full_packet_text(head)
        text = flat(packet)
        # The duty paragraph closes duty 12, whose number and text stay (a test splits the duties on "10. " and "11. ").
        duty = flat(prompts.DUTIES["discovery"])
        twelve = duty.split(" 12. ", 1)[1].split(" 13. ", 1)[0]
        self.assertTrue(twelve.startswith("Establish the current target and effective identity"), twelve[:80])
        self.assertTrue(twelve.endswith(flat(self.DUTY)), twelve[-200:])
        self.assertIn(flat(self.DUTY), text)
        # The template row, and the shape line right under the template's closing fence.
        self.assertEqual(template_of(head)["needed_inputs"], [module().TEMPLATE_ROW])
        under = packet.split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0].rsplit("```", 1)[1]
        self.assertIn(flat(module().SHAPE), flat(under))
        # The Checked-by line names the gate; the exit conditions and the rules carry the exception.
        checked = next(line for line in packet.splitlines() if line.startswith("Checked by: "))
        self.assertIn(self.GATE_WORDS, checked)
        self.assertIn(self.DONE_WHEN, stage_spec.stage("discovery").done_when)
        self.assertIn(flat(self.DONE_WHEN), text)
        self.assertIn(flat(self.RULE), text)

    def test_the_texts_that_state_the_unattended_rule_carry_the_exception(self) -> None:
        reference = flat(run_reference.render({"run_id": "r", "repo": "/repo", "planning_review": "stage"}, Path("/run")))
        self.assertIn("ShipLoop refuses a wait without it. One exception: discovery asks, once, for every input the "
                      "request depends on that only the user can supply (`needed_inputs`).", reference)
        research_loop = flat((ROOT / "skills/shiploop/references/research-loop.md").read_text(encoding="utf-8"))
        self.assertIn("once, together with any other open question. The exception is an input the request depends on "
                      "that was found nowhere: discovery lists it in `needed_inputs` and asks for it there, once, unless "
                      "the request says what to do without it.", research_loop)
        self.assertNotIn("not new result fields", research_loop)
        self.assertIn("`needed_inputs`", research_loop.split("These are descriptive notes", 1)[1][:200])
        spec = (ROOT / "test/shiploop_e2e/SPEC.md").read_text(encoding="utf-8")
        s14 = flat(spec.split("**S-14 Unattended by default.**", 1)[1].split("\n\n", 1)[0])
        self.assertTrue(s14.endswith("Exception (owner, 2026-12-08): an input the request depends on that only the user "
                                     "can supply, and that the request does not say how to do without, is asked for at "
                                     "discovery, once, before anything is planned (`needed_inputs`); the run waits for "
                                     "the reply."), s14[-300:])
        glossary = (ROOT / "skills/shiploop/references/glossary.md").read_text(encoding="utf-8")
        self.assertIn("discovery `needed_inputs`", glossary)


if __name__ == "__main__":
    unittest.main()
