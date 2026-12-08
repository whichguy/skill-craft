"""The concern map (run-insights A1, build plan S2.2): which SDLC concerns each work item touches, decided at plan
and carried to its owning stage.

The run analysis found the step plan's concern surface (duty 9, a free-text plan record) ungated and skipped or
compressed in all four step-plan results it read, while concerns such as concurrency and accessibility were dropped
on the way to code.  So the plan writes, per work item, one short row for every concern in ``CONCERNS``: does it
apply, and if so the decision, where it is anchored (an R-<n>, AD-<n> or file) and the stage that owns it; if not,
why.  The step plan maps every applicable row it owns to the steps that deliver it.  ShipLoop checks the structure
only: whether a decision is good is the review's question, not the gate's.

Plan result::

    "concerns": {"W1": [{"id": "ui", "applies": "yes", "decision": "...", "anchor": "R-3", "owner_stage": "step-plan"},
                        {"id": "messaging", "applies": "no", "reason": "..."}, ...]}

Step-plan result::

    "concerns": [{"id": "ui", "steps": ["S1", "S2"]}]

Items added after the plan (reflect-and-revise or add-work) have no rows. Their step plans map none, and later stages
use the current work and evidence to assess them.

Two rows are followed into the design document (message-design gate, docs/message-design-journal.md 5.4, form b): a
`messaging` row that applies must anchor ``### Messages`` in KNOWLEDGE/architecture.md, and that file must hold the
table plan duty 8 asks for; an `observability` row that applies must name an AD-<n> with an entry there
(``check_design``).  The four plan-stage sessions of 2026-12-07 showed why: Sonnet wrote both, Sol wrote neither, and Sol
was given the result template and every concern row but never printed duty 8.  Still a structure check: whether the
table or the decision is good stays the review's question.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

import shiploop_knowledge_home as knowledge

# The sixteen concerns, each with the one-line question the plan answers for it.
CONCERNS = (
    ("ui", "screens, controls and layout the user sees"),
    ("api", "interfaces other code or systems call"),
    ("messaging", "messages between parties, what carries each and the state change it causes"),
    ("state", "stored or shared state and who owns it"),
    ("migrate-before", "data or schema changes that must land before release"),
    ("migrate-after", "cleanup that follows the release"),
    ("switchover", "how the change reaches its users: deploy, flags, access"),
    ("concurrency", "simultaneous actions and their ordering"),
    ("platform-services", "the platform's own services the item reuses"),
    ("scale", "volume and platform limits"),
    ("security", "access, secrets and least privilege"),
    ("observability", "logs, errors and monitoring"),
    ("config", "configuration and pinned versions"),
    ("setup-interception", "optimistic-action setup-error classification, prescriptive guided setup and role-aware escalation"),
    ("performance", "speed and resource budgets"),
    ("accessibility", "names, keyboard use, contrast and screen readers"),
)
CONCERN_IDS = tuple(name for name, _ in CONCERNS)
_CONCERN_LIST = ", ".join(CONCERN_IDS)
_STEP_PLAN_ROW_SHAPE = '[{"id": "<concern>", "steps": ["S1"]}]'
_OPTIONAL_STEP_PLAN_CONCERNS = (
    f"optionally record applicable step-mapped rows in `concerns`: {_STEP_PLAN_ROW_SHAPE} "
    f"(or pass []/omit; valid ids: {_CONCERN_LIST})."
)
# The stages that can own an applicable concern: step-plan maps it to steps; a later stage delivers it there.
OWNER_STAGES = ("step-plan", "test", "document", "system-test-author", "release-plan", "operations")
# CD stages after release-plan that inspect or execute release-plan's decisions (migration, switchover, config, state).
CD_FOLLOW_STAGES = ("release-check", "release", "release-verify")
# Acceptance reconciles security decisions across owners; it does not own those decisions.
HANDOFF_STAGES = (*OWNER_STAGES[1:], "product-acceptance", *CD_FOLLOW_STAGES)
# The print budget of one work item's applicable rows as a packet prints them (run-insights T-D2).  No gate
# refuses longer rows (owner, 2026-10-28, plan F2): past the budget the packet prints the rows that fit and names the
# run file that holds them all (shiploop_navigator._concern_lines, shiploop_fields).
ROWS_PRINT = 1_200

# The plan's message table (plan duty 8, "messages and channels"): its heading and its header, the one wording the
# result form's line and the refusal print (MessageDesignGateTests pins that the duty prints the same header).
MESSAGES_HEADING = "Messages"
MESSAGES_HEADER = ("Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | "
                   "If repeated, late or lost")
# The result form's two lines under the plan template.  Each opens with `concerns`: a model that prints only the
# template and the lines a search for `concerns` finds still meets them (a-sol, docs/message-design-journal.md 5.3).
MESSAGES_TEMPLATE_LINE = (
    "`concerns`: a `messaging` row that applies anchors KNOWLEDGE/architecture.md `### Messages`, a table headed `"
    + MESSAGES_HEADER + "` with one row per message, whatever carries it (a call or a request counts).")
OBSERVABILITY_TEMPLATE_LINE = (
    "`concerns`: an `observability` row that applies anchors an AD-<n> in KNOWLEDGE/architecture.md. Reuse what "
    "environment.md's `Observability in place` line names; with none, this floor and no more: one record per message "
    "handled and per failure, a correlation ID set at the first hop and carried on every later message, a health check "
    "only where the product is deployed or runs unattended, and the command that reads each in environment.md (a "
    "product that runs only in the person's browser or terminal: its errors shown to the person and written to its "
    "console). Add nothing the request does not name.")
# The plan's Checked-by entries for the two refusals (shiploop_navigator._stage_gates).
GATE_WORDS = (
    ("a `messaging` concern row that applies whose anchor does not name `### Messages`, or a KNOWLEDGE/architecture.md "
     "without a `### Messages` table that has the seven-column header and a filled row"),
    "an `observability` row that applies whose anchor names no AD-<n> entry in KNOWLEDGE/architecture.md",
)
# What each refusal says after its first line: the table's rules and the observability floor, in plan duty 8's words
# (MessageDesignGateTests.test_the_refusal_quotes_duty_eight pins each phrase against the printed duty).
_MESSAGES_RULES = (
    "Header, exactly: `" + MESSAGES_HEADER + "`. One row per message that crosses a boundary between parties, "
    "whatever carries it (a call or a request counts), every cell filled. Handle what a message leads to in the same "
    "call and transaction, unless the further work can outlast or fail apart from the reply its sender waits for, more "
    "than one party reacts to it, its receiver may be unavailable, or its changes have different owners and cannot "
    "commit together: then chain, name which of the four holds, carry one correlation ID from the first message to "
    "the last, and name who finishes a chain that stops midway.")
_OBSERVABILITY_FLOOR = (
    "Reuse what KNOWLEDGE/environment.md's `Observability in place` line names, emitting through it. With none found, "
    "design this floor and no more: one structured record per message handled and per failure, to the runtime's own "
    "log output, with no secrets or personal data; a correlation ID set at the first hop and carried on every later "
    "message; a health check that exercises its real dependencies, only where the product is deployed or runs "
    "unattended; in KNOWLEDGE/environment.md, the command that reads each. A product that runs only in the person's "
    "browser or terminal shows its errors to the person and writes them to its console. Add no collector, agent, "
    "dashboard, alerting service or paid dependency the request does not name.")
_DECISION_ID = re.compile(r"\bAD-\d+\b")


class ConcernError(ValueError):
    """A concern map ShipLoop refuses; the message names the row and the fix."""


def _need(condition: bool, message: str) -> None:
    if not condition:
        raise ConcernError(message)


def _text(value: Any, label: str) -> str:
    _need(isinstance(value, str) and value.strip() != "", label + " must be a nonempty string")
    return " ".join(value.split())


def canonical_plan(value: Any) -> Dict[str, Any]:
    """A plan's ``concerns`` in canonical form: every item lists every concern once, in ``CONCERNS`` order,
    or ``"deferred"`` for a later enrichment work item in a multi-item plan (checked by ``check_plan``)."""
    _need(isinstance(value, Mapping) and value, "concerns is an object keyed by work item ID, each a list of rows "
          '(or "deferred" for a later work item after the first)')
    out: Dict[str, Any] = {}
    for item, rows in value.items():
        if rows == "deferred":
            out[str(item)] = "deferred"
            continue
        _need(isinstance(rows, list), f'concerns for {item} must be a list of rows (or "deferred" for a later item)')
        seen: Dict[str, Dict[str, str]] = {}
        for raw in rows:
            _need(isinstance(raw, Mapping), f"each concern row for {item} is an object")
            name = raw.get("id")
            _need(name in CONCERN_IDS, f'{item}: unknown concern {name!r} (key must be "id"); the concerns are {_CONCERN_LIST}')
            _need(name not in seen, f"{item}: concern {name} is listed twice")
            applies = raw.get("applies")
            if applies == "yes":
                _need(set(raw) == {"id", "applies", "decision", "anchor", "owner_stage"},
                      f"{item}: an applicable concern row is {{id, applies: yes, decision, anchor, owner_stage}} "
                      f"({name})")
                owner = raw.get("owner_stage")
                _need(owner in OWNER_STAGES, f"{item}: concern {name}'s owner_stage must be one of "
                      + ", ".join(OWNER_STAGES))
                row = {"id": name, "applies": "yes", "decision": _text(raw.get("decision"), f"{item} {name} decision"),
                       "anchor": _text(raw.get("anchor"), f"{item} {name} anchor"), "owner_stage": str(owner)}
            elif applies == "no":
                _need(set(raw) == {"id", "applies", "reason"},
                      f"{item}: a concern that does not apply is {{id, applies: no, reason}} ({name})")
                row = {"id": name, "applies": "no", "reason": _text(raw.get("reason"), f"{item} {name} reason")}
            else:
                raise ConcernError(f"{item}: concern {name}'s applies must be yes or no")
            seen[str(name)] = row
        missing = [name for name in CONCERN_IDS if name not in seen]
        _need(not missing, f"{item}: every concern needs a row (applies yes or no); missing: " + ", ".join(missing))
        out[str(item)] = [seen[name] for name in CONCERN_IDS]
    return out


def check_plan(concerns: Mapping[str, Any], item_ids: Sequence[str]) -> None:
    """Every work item of the queue has its rows (or ``"deferred"`` after the first item), and no other item has any.
    Rows of any length are accepted."""
    missing = [item for item in item_ids if item not in concerns]
    _need(not missing, "a done plan maps every concern for every work item: concerns lacks " + ", ".join(missing))
    extra = sorted(set(concerns) - set(item_ids))
    _need(not extra, "concerns names items that are not in work_items: " + ", ".join(extra))
    if item_ids and concerns.get(item_ids[0]) == "deferred":
        raise ConcernError(
            f"{item_ids[0]} is the first work item and cannot defer concerns: map all {len(CONCERN_IDS)} concerns "
            f'for {item_ids[0]} (only later items after {item_ids[0]} may use "deferred")'
        )


def _cell(text: str) -> str:
    """A table cell or heading as the message-design gate compares it: no backticks, ``*`` or ``_``, case and runs of
    whitespace ignored."""
    return " ".join(re.sub(r"[`*_]", "", text).split()).lower()


_MESSAGES_COLUMNS = tuple(_cell(column) for column in MESSAGES_HEADER.split("|"))


def _messages_fault(text: str | None) -> str:
    """What the architecture file lacks of the message table ("" when it has it): the clause after "that file"."""
    if text is None:
        return "does not exist"
    found, rows = knowledge.heading_table(text, lambda title: _cell(title) == _cell(MESSAGES_HEADING))
    if not found:
        return "has no Messages heading"
    if rows is None:
        return "has a Messages heading with no table under it"
    if tuple(_cell(cell) for cell in rows[0]) != _MESSAGES_COLUMNS:
        return "has a Messages table whose header is not the seven columns below"
    data = [row for row in rows[1:] if not all(re.fullmatch(r":?-+:?", cell) for cell in row)]
    if not any(len(row) == len(_MESSAGES_COLUMNS) and all(row) for row in data):
        return "has a Messages table with no row whose seven cells are all filled"
    return ""


def _rows_say(items: Sequence[str], concern: str) -> str:
    return (items[0] + "'s " + concern + " row says" if len(items) == 1
            else "the " + concern + " rows of " + ", ".join(items) + " say")


def check_design(plan_concerns: Mapping[str, Any], repo: Path) -> None:
    """A done plan's applicable ``messaging`` and ``observability`` rows point at what KNOWLEDGE/architecture.md holds.

    A ``messaging`` row that applies has an anchor that names ``Messages`` (any case), and the file has a ``Messages``
    heading (``##`` to ``####``) whose first table has plan duty 8's seven columns and a row with all seven filled.  An
    ``observability`` row that applies has an anchor that names an AD-<n>, and each AD-<n> it names has an entry in the
    file (any entry, Superseded included, as a ``follows`` ID: ``shiploop_primary.check_queue``).  Rows that do not
    apply and ``"deferred"`` items are not read, and the file is opened only when a row needs it.  Every fault is named
    in one refusal, the messages part first, each part's first line the fix and the file's absolute path
    (``knowledge.check``'s form)."""
    def applying(concern: str) -> list[tuple[str, Mapping[str, Any]]]:
        return [(str(item), row) for item, rows in plan_concerns.items() if isinstance(rows, list)
                for row in rows if row.get("id") == concern and row.get("applies") == "yes"]

    messaging, observability = applying("messaging"), applying("observability")
    if not messaging and not observability:
        return
    path = Path(repo) / knowledge.HOME / knowledge.ARCHITECTURE
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else None
    except OSError:
        text = None
    parts = []
    if messaging:
        fault = _messages_fault(text)
        clauses = ([_rows_say([item for item, _ in messaging], "messaging") + " applies: yes, and that file " + fault]
                   if fault else [])
        clauses += [item + "'s messaging anchor (" + json.dumps(row["anchor"], ensure_ascii=False)
                    + ") does not name ### Messages" for item, row in messaging
                    if _cell(MESSAGES_HEADING) not in str(row.get("anchor", "")).lower()]
        if clauses:
            first = ("Write a `### Messages` table in " + str(path) + " and anchor the messaging row there: " if fault
                     else "Anchor the messaging row at the `### Messages` table in " + str(path) + ": ")
            parts.append(first + "; ".join(clauses) + "." + ("\n" + _MESSAGES_RULES if fault else ""))
    if observability:
        held = knowledge.entries(Path(repo), knowledge.ARCHITECTURE)
        clauses = []
        for item, row in observability:
            anchor = str(row.get("anchor", ""))
            named = list(dict.fromkeys(_DECISION_ID.findall(anchor)))
            absent = [ident for ident in named if ident not in held]
            said = (item + "'s observability row says applies: yes, and its anchor ("
                    + json.dumps(anchor, ensure_ascii=False) + ") names ")
            if not named:
                clauses.append(said + "no AD-<n>")
            elif absent:
                clauses.append(said + ", ".join(absent) + (", which has" if len(absent) == 1 else ", which have")
                               + " no entry there")
        if clauses:
            parts.append("Record the observability decision as an AD-<n> under ## Decisions in " + str(path)
                         + " and name it in the observability row's anchor: " + "; ".join(clauses) + ".\n"
                         + _OBSERVABILITY_FLOOR)
    _need(not parts, "\n\n".join(parts))


def _item_rows(plan_concerns: Mapping[str, Any], item: str) -> Sequence[Mapping[str, str]]:
    rows = plan_concerns.get(item, ())
    return rows if isinstance(rows, list) else ()


def owned_rows(plan_concerns: Mapping[str, Any], item: str) -> List[Mapping[str, str]]:
    """The applicable rows of ``item`` that its step plan maps to steps."""
    return [row for row in _item_rows(plan_concerns, item) if row.get("applies") == "yes"
            and row.get("owner_stage") == "step-plan"]


def handoff_rows(plan_concerns: Mapping[str, Any], item: str,
                 stage: str) -> List[Mapping[str, str]]:
    """An item's applicable rows for its owner, security rows for acceptance, or release-plan rows for CD follow-ons."""
    if stage not in HANDOFF_STAGES:
        return []
    return [row for row in _item_rows(plan_concerns, item) if row.get("applies") == "yes"
            and (row.get("id") == "security" if stage == "product-acceptance"
                 else row.get("owner_stage") == ("release-plan" if stage in CD_FOLLOW_STAGES else stage))]


def canonical_step_plan(value: Any) -> List[Dict[str, Any]]:
    """A step plan's ``concerns``: ``[{"id", "steps"}]``, each concern once."""
    _need(isinstance(value, list), 'concerns is a list of {"id": "<concern>", "steps": ["S1"]}')
    out: List[Dict[str, Any]] = []
    seen = set()
    for raw in value:
        _need(isinstance(raw, Mapping) and set(raw) == {"id", "steps"},
              'each step-plan concern row is {"id": "<concern>", "steps": ["<step id>", ...]}')
        name = raw.get("id")
        _need(name in CONCERN_IDS, f'unknown concern {name!r} (key must be "id"); the concerns are {_CONCERN_LIST}')
        _need(name not in seen, f"concern {name} is mapped twice")
        steps = raw.get("steps")
        _need(isinstance(steps, list) and steps and all(isinstance(step, str) and step for step in steps),
              f"concern {name}'s steps must name at least one step")
        seen.add(name)
        out.append({"id": name, "steps": list(steps)})
    return out


def check_step_plan(mapped: Sequence[Mapping[str, Any]], owned: Sequence[Mapping[str, str]],
                    step_ids: Sequence[str], item: str, *, deferred: bool = False) -> None:
    """Every concern the plan gave this step plan is mapped to its steps, and nothing else is.

    When ``deferred`` is True (rolling-wave item without upfront plan rows), ``mapped`` may be empty or name any
    subset of ``CONCERN_IDS`` mapped to valid step IDs.
    """
    got = {row["id"]: row["steps"] for row in mapped}
    if not deferred:
        want = [row["id"] for row in owned]
        unmapped = [name for name in want if name not in got]
        _need(not unmapped, f"{item}'s plan gives this step plan concerns no step delivers: " + ", ".join(unmapped)
              + f". Map each to the steps that deliver it in concerns: {_STEP_PLAN_ROW_SHAPE}")
        stray = [name for name in got if name not in want]
        _need(not stray, "concerns maps concerns the plan does not give this step plan: " + ", ".join(stray))
    for name, steps in got.items():
        unknown = [step for step in steps if step not in step_ids]
        _need(not unknown, f"concern {name} names steps the result does not list: " + ", ".join(unknown))


def deferred_items(plan_concerns: Mapping[str, Any], item_ids: Sequence[str]) -> List[str]:
    """Return ordered work item IDs whose plan concerns were left as ``"deferred"``."""
    return [str(item) for item in item_ids if plan_concerns.get(item) == "deferred"]


def packet_lines(plan_concerns: Mapping[str, Any], item: str) -> List[str]:
    """The step-plan packet's lines for ``item``: its applicable rows, by value; rolling-wave notice when deferred."""
    raw = plan_concerns.get(item)
    if raw == "deferred":
        return [
            "Concerns for " + item + " were deferred at plan (rolling-wave enrichment): assess applicable concerns now "
            "from KNOWLEDGE/ and completed slices; " + _OPTIONAL_STEP_PLAN_CONCERNS
            + " Deferred items are surfaced as a non-blocking checklist at product-acceptance and release-verify."
        ]
    if plan_concerns and item not in plan_concerns:
        return [
            "Concerns for post-plan item " + item + " have no upfront plan map: assess applicable concerns now from "
            "KNOWLEDGE/ and completed slices; " + _OPTIONAL_STEP_PLAN_CONCERNS
        ]
    rows = [row for row in _item_rows(plan_concerns, item) if row.get("applies") == "yes"]
    if not rows:
        return []
    lines = ["Concerns the plan decided for " + item + " (map each owned by step-plan to the steps that deliver it):"]
    lines += ["- " + row["id"] + ": " + row["decision"] + " (" + row["anchor"] + "; owner " + row["owner_stage"] + ")"
              for row in rows]
    return lines


__all__ = ("CD_FOLLOW_STAGES", "CONCERNS", "CONCERN_IDS", "GATE_WORDS", "HANDOFF_STAGES", "MESSAGES_HEADER",
           "MESSAGES_HEADING", "MESSAGES_TEMPLATE_LINE", "OBSERVABILITY_TEMPLATE_LINE", "OWNER_STAGES", "ROWS_PRINT",
           "ConcernError", "canonical_plan", "canonical_step_plan", "check_design", "check_plan", "check_step_plan",
           "deferred_items", "handoff_rows", "owned_rows", "packet_lines")
