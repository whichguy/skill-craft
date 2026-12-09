"""The inputs a request depends on that a run cannot make, listed at discovery and asked for there, once.

A request can depend on something only its owner holds: an API key, an account, a sign-in, a licence, a device, a file
or data.  Discovery already takes stock of what the run can reach (its duty 12); until this field nothing set the
request against that stock, so a run found the gap late, or never, and built a mock in place of the real service the
request asked to see working (docs/shiploop-needed-inputs-journal.md).

So discovery's done result carries ``needed_inputs``: one row per such input (``[]`` when the request depends on
none), with the sentences of RUN/request.md that depend on it and where it already is, by name only, or ``none``.  A row
found nowhere also says where the run looked and what cannot be built or shown working without it, and is settled one of
two ways: the request says what to do without it (``request_says``, an S<n>), or the user was asked and replied
(``user_reply``, their words).  An input found nowhere that neither settles is what the run must ask for: ShipLoop
refuses the done result with one refusal whose first sentence tells the model to ask the user now, once, for every such
input together (a blocked result with a ``present`` wait).  That is the one exception to "unattended" (owner,
2026-12-08); a request that says what to do without an input keeps an unattended run going.

The model decides what belongs in the list: a script cannot tell what a request depends on.  ShipLoop refuses only what
it can check: a missing list, a row without its texts or with a template text left in, a sentence id the request does
not have, a row found nowhere without where it looked or what it lacks, a ``user_reply`` with no reply on record, and an
input found nowhere that nothing settles.  It never checks that ``user_reply`` quotes the saved reply.

Every later packet prints the settled list above its result template when it has rows, and is unchanged when it has
none.  Like ``defaults``, the stored shape is loose (a list of mappings of text or lists of text, so every saved run
loads whatever a later edit does to the field set) and the exact shape is held at the CLI gate only.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import shiploop_planning_revision as planning_revision
import shiploop_request as request_file
import shiploop_stage_spec as stage_spec
import shiploop_store as store
from shiploop_results import decision_path

STAGE = "discovery"
STAGES = frozenset((STAGE,))
FIELD = "needed_inputs"
# The keys every row carries; the two a row found nowhere adds; the two that settle such a row (at most one).
REQUIRED = ("input", "needed_by", "found")
NOWHERE = ("looked", "without")
SETTLED_BY = ("request_says", "user_reply")
FIELDS = REQUIRED + NOWHERE + SETTLED_BY
NONE = "none"
# The awaiting kinds whose reply settles a row found nowhere (a service wait has no person's words).
REPLY_KINDS = ("answer", "present")
# The one row the result template prints, to replace or delete.  A text equal to any of its texts is a placeholder,
# whichever key it sits in (the ``defaults`` form): a text that merely starts and ends with angle brackets is not.
TEMPLATE_ROW = {
    "input": "<a key, account, sign-in, licence, device, file or data the request depends on and this run cannot make>",
    "needed_by": ["<S<n> of RUN/request.md that depends on it>"],
    "found": "<where it already is, by name only (an environment variable's NAME, a credential binding, a signed-in "
             "CLI), or none>",
}
SHAPE = ('needed_inputs: one row per input the request depends on that this run cannot make; [] when it depends on '
         'none. A row with "found": "none" also gives looked (the places checked) and without (what cannot be built or '
         'shown working without it), and is settled by request_says (the S<n> of the request that says what to do '
         'without it) or, after you asked the user, by user_reply (their words about it).')
EMPTY = "[] when it depends on none"
# The words the stage's Checked-by line adds for this gate (``shiploop_navigator._stage_gates``).
GATE_WORDS = ("a missing needed_inputs list, a row that is incomplete or still holds a template placeholder, a "
              "needed_by or request_says that names no sentence of RUN/request.md, or an input found nowhere that "
              "neither the request nor the user's reply settles")
HEADING = "Inputs from outside this run, settled at discovery:"
RULE = ("Use a found input by its name, never its value. A check that needs an input not supplied is an open item for "
        "the user: do not ask for it again.")
# What the stages after discovery are: the ones whose packets print the settled list.
LATER = frozenset(stage_spec.STAGES[stage_spec.STAGES.index(STAGE) + 1:])
_SENTENCE = re.compile(r"^S(\d{1,4})$")


def _placeholder_texts() -> frozenset[str]:
    texts = []
    for value in TEMPLATE_ROW.values():
        texts.extend(value if isinstance(value, list) else [value])
    return frozenset(" ".join(text.split()) for text in texts)


_PLACEHOLDERS = _placeholder_texts()


class NeededInputsError(ValueError):
    """Raised when a needed_inputs list is missing or malformed, or leaves an input found nowhere unsettled."""


def _need(condition: bool, message: str) -> None:
    if not condition:
        raise NeededInputsError(message)


def _is_placeholder(text: str) -> bool:
    """A template placeholder left in: the text is one of the template row's own texts, whichever key it sits in."""
    return " ".join(text.split()) in _PLACEHOLDERS


def _text(value: Any) -> str:
    """One line of plain text: a model-written text with its line breaks and runs of spaces folded."""
    return " ".join(str(value).split())


def is_none(found: Any) -> bool:
    """Whether a row's ``found`` says the input is nowhere (``none``, in any case)."""
    return isinstance(found, str) and found.strip().lower() == NONE


def canonical(value: Any) -> list[dict[str, Any]]:
    """The canonical list for a done result's ``needed_inputs`` field: shape only, so a saved result always loads."""
    _need(isinstance(value, list), f"needed_inputs must be a list ({EMPTY}); " + SHAPE)
    rows = []
    for index, entry in enumerate(value):
        _need(isinstance(entry, Mapping) and all(
            isinstance(key, str) and (isinstance(text, str) or isinstance(text, list)
                                      and all(isinstance(item, str) for item in text))
            for key, text in entry.items()),
              f"needed_inputs[{index}] must be an object of text values (needed_by: a list of text); " + SHAPE)
        rows.append({key: [item.strip() for item in text] if isinstance(text, list) else text.strip()
                     for key, text in entry.items()})
    return rows


def recorded(state: Mapping[str, Any]) -> list[Mapping[str, Any]] | None:
    """The list of the current accepted done discovery result; None when that result has none (unmeasured, not zero)."""
    action = planning_revision.current_actions(state).get((None, STAGE))
    result = (state.get("accepted") or {}).get(action) if action else None
    entries = result.get(FIELD) if isinstance(result, Mapping) else None
    return list(entries) if isinstance(entries, list) else None


def reply_on_record(root: Path, state: Mapping[str, Any]) -> str | None:
    """The run-relative decision record of the user's latest reply to a discovery wait, or None.

    A reply is on record when the history holds an accepted blocked discovery result whose wait is a question
    (``answer``) or steps for a person (``present``), and that action's decision record has a nonblank ``reply``.
    """
    history = state.get("history") or ()
    accepted = state.get("accepted") or {}
    for row in reversed(list(history)):
        if not (isinstance(row, Mapping) and row.get("stage") == STAGE and row.get("outcome") == "blocked"
                and isinstance(row.get("action"), str)):
            continue
        result = accepted.get(row["action"])
        wait = result.get("awaiting") if isinstance(result, Mapping) else None
        if not (isinstance(wait, Mapping) and wait.get("kind") in REPLY_KINDS):
            continue
        relative = decision_path(row["action"])
        try:
            decision = store.read_record(Path(root) / relative)
        except Exception:  # noqa: BLE001 - a missing or unreadable record is no reply on record
            continue
        reply = decision.get("reply") if isinstance(decision, Mapping) else None
        if isinstance(reply, str) and reply.strip():
            return relative
    return None


def _label(index: int, entry: Mapping[str, Any]) -> str:
    """How a refusal names a row: by its input when that is usable text, else by its place in the list."""
    name = entry.get("input")
    if isinstance(name, str) and name.strip() and not _is_placeholder(name):
        return f'needed_inputs row "{_text(name)}"'
    return f"needed_inputs[{index}]"


def _check_text(label: str, name: str, text: Any) -> None:
    _need(isinstance(text, str), f"{label}: {name} must be text; " + SHAPE)
    _need(bool(text.strip()), f"{label}: {name} is empty; " + SHAPE)
    _need(not _is_placeholder(text), f"{label}: {name} still holds the template placeholder: write it, or delete the "
          f"row when the request does not depend on it ({EMPTY})")


def _check_row(index: int, entry: Any) -> None:
    """Rule 2 for one row: an object with exactly its keys, each nonblank text that is no template placeholder."""
    _need(isinstance(entry, Mapping), f"needed_inputs[{index}] must be an object; " + SHAPE)
    label = _label(index, entry)
    extra = sorted(str(key) for key in entry if key not in FIELDS)
    missing = [name for name in REQUIRED if name not in entry]
    _need(not extra and not missing, label + " "
          + " and ".join(part for part in ("lacks " + ", ".join(missing) if missing else "",
                                           "has the unknown " + ", ".join(extra) if extra else "") if part)
          + "; " + SHAPE)
    _check_text(label, "input", entry["input"])
    needed_by = entry["needed_by"]
    _need(isinstance(needed_by, list) and bool(needed_by),
          f"{label}: needed_by must be a nonempty list of the S<n> of RUN/{request_file.REQUEST_FILE} that depend on "
          "it; " + SHAPE)
    for sentence in needed_by:
        _check_text(label, "needed_by", sentence)
    _check_text(label, "found", entry["found"])
    if is_none(entry["found"]):
        for name in (*NOWHERE, *SETTLED_BY):
            if name in entry:
                _check_text(label, name, entry[name])
        _need(not all(name in entry for name in SETTLED_BY),
              f"{label} has both request_says and user_reply: keep the one that settles it (the request's sentence "
              "that says what to do without it, or the user's words about it)")
    else:
        stray = [name for name in (*NOWHERE, *SETTLED_BY) if name in entry]
        _need(not stray, f"{label} is found, so it carries no {', '.join(stray)}: those belong to a row found "
              f'nowhere ("found": "none"). Delete {"it" if len(stray) == 1 else "them"}, or set found to none if the '
              "input is nowhere")


def _check_sentence(label: str, name: str, sentence: str, count: int) -> None:
    number = _SENTENCE.fullmatch(sentence.strip())
    _need(number is not None and 1 <= int(number.group(1)) <= count,
          f"{label}: {name} {sentence.strip()!r} is not a sentence of the request (S1..S{count}, "
          f"RUN/{request_file.REQUEST_FILE}): name each by its S<n> there")


def _names(rows: Sequence[Mapping[str, Any]]) -> str:
    return "; ".join(_text(row["input"]) for row in rows)


def ask_message(rows: Sequence[Mapping[str, Any]], reply: str | None = None) -> str:
    """Rule 6: one refusal for every row found nowhere that nothing settles; its first sentence carries the instruction.

    Before any reply is on record it tells the model to ask the user now, once, for all of them together, and gives the
    blocked result to submit.  With a reply on record (``reply``, its decision record) it tells the model to settle each
    row from that reply instead: telling it the user has not been asked would have it ask twice.
    """
    one = len(rows) == 1
    if reply is not None:
        return (f"Settle {_names(rows)} from the user's reply on record (RUN/{reply}): put their words about "
                f"{'it' if one else 'each'} in the row's user_reply, or name the "
                "request sentence that says what to do without it in request_says. Ask again, once and for all of them "
                "together, only for an input the reply says nothing about: one blocked result with no needed_inputs "
                "key and an awaiting of kind present.")
    return (f"Ask the user now for {_names(rows)}: the request depends on {'it' if one else 'them'}, "
            f"{'it was' if one else 'they were'} found nowhere, and the user has not been asked. Submit one blocked "
            f"result for {'it' if one else 'all of them'}, with no needed_inputs key: "
            '{"outcome": "blocked", "summary": "<what is needed and which part of the request needs it>", '
            '"awaiting": {"kind": "present", "steps": ["<per input: what it is, where to get or create it, and where '
            'to put it so this run finds it by name (never in a reply); or to answer: go on without it>"], "report": '
            '"<per input: the name it is now under, or: go on without it>", "no_default": "<the request sentence that '
            'depends on it>"}}. If the request itself says what to do without an input, name that sentence in the '
            "row's request_says instead.")


def check_submitted(root: Path, state: Mapping[str, Any], stage: str, result: Any) -> None:
    """Refuse a submitted done discovery result without a usable, settled list; runs at the CLI gates only.

    The rules run in order over every row, so a row is named by the first fault the list has: the key is missing; a row
    is not an object of its keys, each text and no template text; a needed_by or request_says names no sentence of the
    request; a row found nowhere lacks looked or without; a user_reply has no reply on record; and last, every row found
    nowhere that nothing settles, in one refusal.
    """
    if stage not in STAGES or not isinstance(result, Mapping) or result.get("outcome") != "done":
        return
    _need(FIELD in result, f"a done {stage} result lists needed_inputs, and this one has no needed_inputs key. " + SHAPE
          + " The template's row: " + json.dumps(TEMPLATE_ROW, ensure_ascii=False))
    entries = result[FIELD]
    _need(isinstance(entries, list), f"needed_inputs must be a list ({EMPTY}); " + SHAPE)
    for index, entry in enumerate(entries):
        _check_row(index, entry)
    count = len(request_file.sentences(state.get("prompt") or ""))
    for index, entry in enumerate(entries):
        for sentence in entry["needed_by"]:
            _check_sentence(_label(index, entry), "needed_by", sentence, count)
        if is_none(entry["found"]) and "request_says" in entry:
            _check_sentence(_label(index, entry), "request_says", entry["request_says"], count)
    nowhere = [(index, entry) for index, entry in enumerate(entries) if is_none(entry["found"])]
    for index, entry in nowhere:
        missing = [name for name in NOWHERE if name not in entry]
        _need(not missing, f"{_label(index, entry)} is found nowhere (found: none) and lacks {' and '.join(missing)}: "
              "give looked (the places checked) and without (what cannot be built or shown working without it)")
    reply = reply_on_record(root, state)
    for index, entry in nowhere:
        _need("user_reply" not in entry or reply is not None,
              f"{_label(index, entry)} has user_reply, but no reply from the user is on record for discovery: ask "
              "first (a blocked result with awaiting), or remove user_reply.")
    unsettled = [entry for _index, entry in nowhere if not any(name in entry for name in SETTLED_BY)]
    _need(not unsettled, ask_message(unsettled, reply) if unsettled else "")


def shows(state: Mapping[str, Any], stage: str) -> bool:
    """Whether ``stage``'s packet prints the settled list: a stage after discovery, in an active run, outside a review."""
    return stage in LATER and state.get("status") == "active" and not state.get("active_improve")


def row_line(row: Mapping[str, Any]) -> str:
    """One row as the later packets print it, whole: found where, or how the request or the user settled it."""
    name = _text(row.get("input", ""))
    if not is_none(row.get("found")):
        return f"  - {name}: found: {_text(row.get('found', ''))}"
    if str(row.get("request_says", "")).strip():
        return f"  - {name}: not supplied; the request says what to do without it ({_text(row['request_says'])})"
    if str(row.get("user_reply", "")).strip():
        return f"  - {name}: not supplied; the user: \"{_text(row['user_reply'])}\""
    return f"  - {name}: not supplied"


def packet_lines(state: Mapping[str, Any], stage: str) -> list[str]:
    """What a packet after discovery prints right above its result template: every row of discovery's accepted list,
    whole, and the rule for using them; nothing for an empty or absent list or where ``shows`` says no."""
    entries = recorded(state)
    if not entries or not shows(state, stage):
        return []
    return [HEADING, *(row_line(row) for row in entries if isinstance(row, Mapping)), RULE]


__all__ = (
    "EMPTY",
    "FIELD",
    "FIELDS",
    "GATE_WORDS",
    "HEADING",
    "LATER",
    "NONE",
    "NOWHERE",
    "REQUIRED",
    "RULE",
    "SETTLED_BY",
    "SHAPE",
    "STAGE",
    "STAGES",
    "TEMPLATE_ROW",
    "NeededInputsError",
    "ask_message",
    "canonical",
    "check_submitted",
    "is_none",
    "packet_lines",
    "recorded",
    "reply_on_record",
    "row_line",
    "shows",
)
