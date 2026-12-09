"""Result normalisation, revisit summaries, and canonical handoff validation."""

from __future__ import annotations

from collections.abc import Mapping
import re
import json
from pathlib import Path
from typing import Any, NamedTuple


_NAV = None


def _nav():
    if _NAV is not None:
        return _NAV
    import shiploop_navigator as nav
    return nav

_FOLLOWS_ENTRY_ID = re.compile(r"^(?:R|NFR|AD)-\d+$")


def _normalise_work_items(value: Any, *, allow_empty: bool) -> list[dict[str, Any]]:
    _nav()._need(isinstance(value, list), "work_items must be a list")
    _nav()._need(allow_empty or bool(value), "work_items must not be empty")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in value:
        _nav()._need(isinstance(raw, Mapping), "work item must be an object")
        keys = set(raw)
        _nav()._need(keys <= {"id", "title", "follows", "context", "slice"} and {"id", "title"} <= keys,
              "work item has unsupported or missing fields")
        item_id = raw.get("id")
        _nav()._need(isinstance(item_id, str) and _nav()._WORK_ITEM_ID.fullmatch(item_id) is not None,
              "unsafe work item ID")
        _nav()._need(item_id not in seen, "duplicate work item ID")
        seen.add(item_id)
        row: dict[str, Any] = {"id": item_id, "title": _nav()._text(raw.get("title"), "work item title")}
        if "slice" in raw:
            kind = raw["slice"]
            _nav()._need(isinstance(kind, str) and kind in _nav().WORK_ITEM_SLICES,
                  "work item " + item_id + "'s slice must be one of " + ", ".join(_nav().WORK_ITEM_SLICES))
            row["slice"] = kind
        if "follows" in raw:
            # Shape only: the IDs' entries and the primary requirements' coverage are checked at the CLI gates
            # (shiploop_primary.check_queue, F3 of the 2026-10-28 plan).
            follows = raw["follows"]
            _nav()._need(isinstance(follows, list) and all(isinstance(ident, str) and _FOLLOWS_ENTRY_ID.fullmatch(ident)
                                                    for ident in follows)
                  and len(set(follows)) == len(follows),
                  "work item " + item_id + "'s follows is a list of the R-<n> it serves and the AD-<n> it follows "
                  '(or NFR-<n>), each once, such as ["R-3", "AD-2"] ([] when none)')
            row["follows"] = list(follows)
        if "context" in raw:
            row["context"] = _nav()._text(raw.get("context"), "work item context")
        rows.append(row)
    return rows


def _normalise_choices(value: Any, stage: str) -> dict[str, bool]:
    _nav()._need(stage == "document", "choices are allowed only at document")
    _nav()._need(isinstance(value, Mapping) and set(value) == {"skill_required"},
          "choices must contain only skill_required")
    required = value.get("skill_required")
    _nav()._need(type(required) is bool, "choices.skill_required must be boolean")
    return {"skill_required": required}


def _normalise_lint_waivers(value: Any) -> list[dict[str, str]]:
    """Implement-gate waivers: each names one finding ID the gate printed and why it stays."""
    _nav()._need(isinstance(value, list), "lint_waivers must be a list")
    waivers: list[dict[str, str]] = []
    seen: set[str] = set()
    for entry in value:
        _nav()._need(isinstance(entry, Mapping) and set(entry) == {"id", "reason"},
              "each lint waiver must contain exactly id and reason")
        finding = entry.get("id")
        _nav()._need(isinstance(finding, str) and _nav().lint._FINDING_ID_RE.fullmatch(finding) is not None,
              "lint waiver id must be a finding ID the lint gate printed, such as L0123456789")
        _nav()._need(finding not in seen, "lint waiver ids must be unique")
        seen.add(finding)
        waivers.append({"id": finding, "reason": _nav()._text(entry.get("reason"), "lint waiver reason")})
    return waivers


def _normalise_awaiting(value: Any) -> dict[str, Any]:
    """What a blocked result waits on: a person's decision, a person's action, or an outside service.

    ``{"kind": "answer", "question": str, "options": [str, ...]?, "no_default": str}``,
    ``{"kind": "present", "steps": [str, ...], "report": str, "no_default": str}`` or
    ``{"kind": "service", "service": str, "check": str, "no_default": str}``.
    ``no_default`` says why the run cannot proceed on a recorded default (SPEC S-14:
    runs are unattended; a person is prompted only as a last resort). New
    submissions must carry it (``_check_submitted_awaiting``); saved runs load without it.
    """
    _nav()._need(isinstance(value, Mapping), "awaiting must be an object")
    kind = value.get("kind")
    if kind == "answer":
        _nav()._need(set(value) <= {"kind", "question", "options", "no_default"} and "question" in value,
              "an answer wait has kind, question, no_default and optional options")
        awaiting: dict[str, Any] = {"kind": kind, "question": _nav()._text(value["question"], "awaiting question")}
        if "no_default" in value:
            awaiting["no_default"] = _nav()._text(value["no_default"], "awaiting no_default")
        if "options" in value:
            options = value["options"]
            _nav()._need(isinstance(options, list) and len(options) >= 2,
                  "awaiting options must list at least two choices")
            awaiting["options"] = [_nav()._text(option, "awaiting option") for option in options]
        return awaiting
    if kind == "service":
        _nav()._need(set(value) - {"no_default"} == {"kind", "service", "check"},
              "a service wait has kind, service, check and no_default")
        service: dict[str, Any] = {"kind": kind, "service": _nav()._text(value["service"], "awaiting service"),
                                   "check": _nav()._text(value["check"], "awaiting check")}
        if "no_default" in value:
            service["no_default"] = _nav()._text(value["no_default"], "awaiting no_default")
        return service
    _nav()._need(kind == "present", "awaiting kind must be answer, present or service")
    _nav()._need(set(value) - {"no_default"} == {"kind", "steps", "report"},
          "a present wait has kind, steps, report and no_default")
    steps = value["steps"]
    _nav()._need(isinstance(steps, list) and steps, "awaiting steps must be a nonempty list")
    present: dict[str, Any] = {"kind": kind, "steps": [_nav()._text(step, "awaiting step") for step in steps],
                               "report": _nav()._text(value["report"], "awaiting report")}
    if "no_default" in value:
        present["no_default"] = _nav()._text(value["no_default"], "awaiting no_default")
    return present


def _check_submitted_delivery(state: Mapping[str, Any], action_id: str, stage: str, result: Any) -> None:
    """A marked run's release-plan done that leaves the delivery contract unsettled, refused at the stage's own complete
    and its check (``consumer_delivery.validate_settled``), not only when its Improve review is imported."""
    try:
        _nav().consumer_delivery.validate_settled(state, action_id, stage, result)
    except _nav().consumer_delivery.ConsumerDeliveryError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_awaiting(result: Any) -> None:
    """Refuse a new wait on a person that does not say why a recorded default would not do (S-14)."""
    wait = result.get("awaiting") if isinstance(result, Mapping) else None
    if isinstance(wait, Mapping):
        beside = isinstance(result, Mapping) and "no_default" in result
        _nav()._need(str(wait.get("no_default") or "").strip() != "",
              "ShipLoop runs unattended: take a stated default, record it as an assumption and continue, "
              "or record a person-only step as an open item and continue. Prompt the user (awaiting) only "
              "when nothing further can proceed without them, and say why in awaiting.no_default. "
              + ("The result has no_default beside awaiting: move it inside awaiting. " if beside else
                 "If nothing else can proceed, add no_default inside awaiting. ")
              + "The wait is " + _nav().AWAITING_SHAPE + "; then run the same callback again.")


def awaiting(state: Mapping[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """The blocked action and what it waits on, when the run is blocked on a person."""
    if state.get("status") != "blocked" or not state.get("history"):
        return None
    action = state["history"][-1]["action"]
    wait = state["accepted"].get(action, {}).get("awaiting")
    return (action, dict(wait)) if isinstance(wait, Mapping) else None


def decision_path(action: str) -> str:
    """Run-relative path of the decision record for ``action``."""
    return "decisions/" + action + ".md"


def _replan_delta_lines(root: Path, state: Mapping[str, Any], stage: str) -> list[str]:
    """After an add-work whose corrective items changed only non-code paths, scope this outer stage to the delta.

    The stage still runs (the delivery contract needs its fresh evidence); the
    packet names what changed and the result this stage accepted before the
    add-work, so unchanged rows are cited rather than redone.
    """
    if stage not in _nav().guidance.OUTER:
        return []
    history = state["history"]
    replans = [index for index, row in enumerate(history) if row["outcome"] == "add-work"]
    if not replans:
        return []
    last_replan = replans[-1]
    corrective = [row["id"] for row in state["accepted"][history[last_replan]["action"]].get("work_items", ())]
    if not corrective or any(item not in state["completed_work_items"] for item in corrective):
        return []
    if any(_nav().item_scope.no_test_item(state, item) is None for item in corrective):
        return []
    paths = sorted({path for item in corrective for path in _nav().item_scope.declared(state, item)})
    before = [row for row in history[:last_replan] if row["stage"] == stage and row["outcome"] == "done"]
    lines = ["", "Delta after the add-work at " + history[last_replan]["stage"] + ": the corrective item"
             + ("s " if len(corrective) > 1 else " ") + ", ".join(corrective)
             + " changed only non-code paths: " + ", ".join(paths) + "."]
    if before:
        lines.append("This stage's result before the add-work: " + str(root / "results" / (before[-1]["action"] + ".md"))
                     + ". Keep its evidence for everything these paths do not affect and cite it; author, run, "
                     "plan or check only what they affect, and say in the summary which rows are new and which "
                     "are carried over.")
    else:
        lines.append("Scope this stage to what these paths affect, and cite the accepted evidence for the rest.")
    return lines


class SentBack(NamedTuple):
    """What a revisited stage's packet names (``_sent_back_results``)."""
    count: int               # how many times the item has been sent back
    previous: str | None     # this stage's last accepted result for the item before the latest send-back; None if none
    sent_back: str           # the send-back result's action
    plan_before: str | None  # the item's last accepted step plan before the latest send-back
    spec_before: str | None  # the item's last accepted test spec before the latest send-back


def _sent_back_results(state: Mapping[str, Any], stage: str, workitem: str | None) -> SentBack | None:
    """For the first packet of a ``REVISIT_STAGES`` stage after the item's latest send-back: what it is re-entering.

    ``None`` for another stage, a first visit, an item never sent back, or once the stage has an accepted result after
    the send-back (a later implement step of the amended plan is no revisit).  A recorded send-back always has its row,
    and a redone step plan an earlier accepted one, in the append-only history; a state without them did not come
    through the gate, so it is refused rather than rendered without them.
    """
    if stage not in _nav().REVISIT_STAGES or workitem is None or not state["revisions"].get(workitem):
        return None
    history = state["history"]
    accepted = state.get("accepted") or {}
    revised = [index for index, row in enumerate(history)
               if row["workitem"] == workitem and _nav()._is_item_revision_row(row, accepted)]
    _nav()._need(revised, "work item " + workitem + " records a send-back but no send-back result")
    latest = revised[-1]

    def done(rows: Any, name: str) -> list[str]:
        return [row["action"] for row in rows
                if row["workitem"] == workitem and row["stage"] == name and row["outcome"] == "done"]

    if done(history[latest + 1:], stage):
        return None
    earlier = done(history[:latest], stage)
    if stage == _nav().stage_spec.SEND_BACK_TO:
        _nav()._need(earlier, "work item " + workitem + " was sent back to " + stage + " without an earlier accepted "
              + stage + " result")
    plans, specs = done(history[:latest], _nav().stage_spec.SEND_BACK_TO), done(history[:latest], "test-spec")
    return _nav().SentBack(state["revisions"][workitem], earlier[-1] if earlier else None, history[latest]["action"],
                    plans[-1] if plans else None, specs[-1] if specs else None)


def _id_changes(before: Any, after: Any, key: str = "id") -> tuple[list[str], list[str], list[str]]:
    """(added, removed, changed) identities of two lists of rows, each row named by ``key``.  A step's ``done`` mark is
    no change: fix forward adds it to a done step's row, which stays as written."""
    def rows(value: Any) -> dict[str, str]:
        return {str(row.get(key)): json.dumps({name: field for name, field in row.items() if name != "done"},
                                              sort_keys=True)
                for row in value or () if isinstance(row, Mapping)}
    old, new = rows(before), rows(after)
    return ([ident for ident in new if ident not in old], [ident for ident in old if ident not in new],
            [ident for ident in new if ident in old and new[ident] != old[ident]])


def _change_text(field: str, before: Any, after: Any, key: str = "id") -> str | None:
    """``"<field> added A, removed B, changed C"`` for the rows that differ, or None when none does."""
    added, removed, changed = _nav()._id_changes(before, after, key)
    if key != "id":  # rows without IDs (test commands) are counted, not named
        parts = [str(len(names)) + " " + word for names, word in ((added, "added"), (removed, "removed")) if names]
    else:
        parts = [word + " " + ", ".join(names) for names, word in ((added, "added"), (removed, "removed"),
                                                                   (changed, "changed")) if names]
    return field + " " + ", ".join(parts) if parts else None


def _upstream_line(state: Mapping[str, Any], stage: str, workitem: str, sent: SentBack) -> str:
    """Which IDs the redone upstream results added, removed or changed since this stage's previous result."""
    if stage == _nav().stage_spec.SEND_BACK_TO:
        return ("Changed upstream since your previous step plan: nothing (a send-back reruns no planning stage); the "
                "result that sent the item back says what to change.")
    accepted = state.get("accepted") or {}
    old_plan = accepted.get(sent.plan_before) if sent.plan_before else None
    new_action, new_plan = _nav().test_loop._step_plan(state, workitem)
    changes = [text for text in (
        _nav()._change_text(field, (old_plan or {}).get(field), new_plan.get(field))
        for field in ("criteria", "steps", "expectations")) if text]
    commands = _nav()._change_text("test_commands", (old_plan or {}).get("test_commands"), new_plan.get("test_commands"),
                            key="command")
    changes += [commands] if commands else []
    sources = ["step plan RUN/results/" + str(sent.plan_before) + ".md -> RUN/results/" + str(new_action) + ".md"]
    new_spec = _nav().planning_revision.current_actions(state).get((workitem, "test-spec")) if stage == "implement" else None
    if sent.spec_before and new_spec:
        cases = _nav()._change_text("test_cases", (accepted.get(sent.spec_before) or {}).get("test_cases"),
                             (accepted.get(new_spec) or {}).get("test_cases"))
        changes += [cases] if cases else []
        sources.append("test spec RUN/results/" + sent.spec_before + ".md -> RUN/results/" + new_spec + ".md")
    if old_plan is None or not new_action:
        return "Changed upstream since your previous " + stage + " result: not computed (no earlier step plan recorded)."
    return ("Changed upstream since your previous " + stage + " result (" + "; ".join(sources) + "): "
            + ("; ".join(changes) if changes else "no criterion, step, expectation, test command or test case changed")
            + ".")


def _previous_step_results(state: Mapping[str, Any], workitem: str) -> dict[str, str]:
    """Inline route: each step ID -> its last accepted implement action before the item's latest send-back ({} when the
    item was never sent back).  An inline step is one action, accepted in plan order (``implement_progress``), so the
    done implement rows after each accepted step plan pair with that plan's steps."""
    history = state["history"]
    accepted = state.get("accepted") or {}
    sends = [index for index, row in enumerate(history)
             if row["workitem"] == workitem and _nav()._is_item_revision_row(row, accepted)]
    found: dict[str, str] = {}
    steps: list[str] = []
    for row in history[:sends[-1]] if sends else ():
        if row["workitem"] != workitem or row["outcome"] != "done":
            continue
        if row["stage"] == _nav().stage_spec.SEND_BACK_TO:
            # A step an amendment kept as done (fix forward) is built once, before the amendment: it has no row here.
            steps = [str(step.get("id")) for step in state["accepted"][row["action"]].get("steps") or ()
                     if step.get("done") is not True]
        elif row["stage"] == "implement" and steps:
            found[steps.pop(0)] = row["action"]
    return found


def _step_revisit_line(state: Mapping[str, Any], root: Path | None, workitem: str) -> str | None:
    """The line naming the current inline step's own previous result and commit after a send-back (build plan S3.4), or
    None: another route, no send-back, or a step with no earlier result."""
    view = _nav().step_view(state, workitem)
    if view is None:
        return None
    step = str(view.step.get("id"))
    previous = _nav()._previous_step_results(state, workitem).get(step)
    if previous is None:
        return None
    commit = _nav().step_commit(root, previous) if root is not None else None
    return ("Step " + step + "'s previous accepted result, before the send-back: RUN/results/" + previous + ".md"
            + (" and its commit " + commit[:12] + " (git show " + commit[:12] + " lists its change; the checkout holds it)"
               if commit else "") + ". Untrusted host report: revalidate what you carry over.")


def _revisit_lines(state: Mapping[str, Any], stage: str, workitem: str | None, root: Path | None = None) -> list[str]:
    """The four lines of a revisited stage's head (``_sent_back_results``): why it is back, its previous accepted result,
    what changed upstream, and the rule to keep unchanged rows with their IDs.

    ``planning_revision.current_actions`` drops the item's earlier results from "Results this stage builds on" once it
    is sent back, so a model holding only this packet could not find what it is asked to amend.  The files are the ones
    ``_new_result_records`` always writes.  Tier P1: before 2026-10-17 the lines were file-only (packet review C2-1).
    """
    if state["status"] != "active" or state.get("active_improve"):
        return []
    if workitem is None and stage in _nav().stage_spec.OUTER_SEND_BACK_TO.values():
        return _nav()._outer_revisit_lines(state, stage)
    sent = _nav()._sent_back_results(state, stage, workitem)
    step_line = _nav()._step_revisit_line(state, root, workitem) if stage == "implement" and workitem else None
    if sent is None:
        # A later step of the redone plan: only its own previous result, when it had one (per-step revisit, S3.4).
        return [step_line] if step_line else []
    sending = state["accepted"][sent.sent_back]
    by = next(row["stage"] for row in state["history"] if row["action"] == sent.sent_back)
    summary = " ".join(_nav()._bounded_packet_text(str(sending.get("summary", "")), limit=_nav().REVISIT_SUMMARY).split())
    previous = ("RUN/results/" + sent.previous + ".md (accepted host report, untrusted; revalidate what you carry over)"
                if sent.previous else "none (this stage had no accepted result for " + str(workitem)
                + " before the send-back)")
    view = _nav().step_view(state, workitem) if stage == "implement" else None
    if view is not None and sent.previous and step_line is None:
        # Another step's result is not this step's (S3.4): say this one had none.
        previous = ("none for step " + str(view.step.get("id")) + " (it had no accepted result before the send-back; "
                    "the item's earlier steps' changes are in the checkout)")
    replan_info = sending.get("replan_remaining") if isinstance(sending, Mapping) else None
    if isinstance(replan_info, Mapping):
        affects = ", ".join(map(str, replan_info.get("affects") or ()))
        revisit_head = (f"Revisit: {by} committed completed step(s) and reopened remaining steps of {workitem} "
                        f"(fix-forward {sent.count})"
                        + ("; this packet asks for an amended plan, not a new one" if stage == _nav().stage_spec.SEND_BACK_TO else "")
                        + ". Why (replan_remaining, untrusted): \""
                        + _nav()._bounded_packet_text(str(replan_info.get("reason", "")), limit=_nav().REVISIT_SUMMARY)
                        + ("\" (affects: " + affects + ")" if affects else "\"")
                        + " Summary: \"" + summary + "\" Evidence: RUN/results/" + sent.sent_back + ".md.")
    else:
        revisit_head = (f"Revisit: {by} sent {workitem} back to {_nav().stage_spec.SEND_BACK_TO} (send-back "
                        f"{sent.count})"
                        + ("; this packet asks for an amended plan, not a new one" if stage == _nav().stage_spec.SEND_BACK_TO else "")
                        + ". Why (its summary, untrusted): \"" + summary + "\" Evidence: RUN/results/" + sent.sent_back + ".md.")
    return [
        revisit_head,
        step_line or ("Your previous accepted " + stage + " result: " + previous + "."
                      + (" The tree may hold an earlier attempt's edits: git status shows them." if stage == "implement"
                         else "")),
        _nav()._upstream_line(state, stage, str(workitem), sent),
        "Keep unchanged rows with their IDs: carry over as written every row the send-back result and the changes above do "
        "not touch; change or add only what they require."
        + (" Submit the whole amended plan: it replaces the previous one." if stage == _nav().stage_spec.SEND_BACK_TO else ""),
        *_nav()._fix_forward_lines(state, stage, workitem),
    ]


def _fix_forward_lines(state: Mapping[str, Any], stage: str, workitem: str | None) -> list[str]:
    """What a revisited step plan or test spec keeps fixed (fix forward, docs/shiploop-fix-forward-design-2026-11-12.md):
    the done steps' rows to copy, or the cases due at them.  [] when no step was done at the send-back."""
    if stage == _nav().stage_spec.SEND_BACK_TO:
        rows = _nav().fix_forward_rows(state, workitem)
        if not rows:
            return []
        ids = ", ".join(row["id"] for row in rows)
        return ["Fix forward: " + ids + (" is" if len(rows) == 1 else " are") + " done (reviewed and committed) and "
                "never runs again. Start steps with these rows exactly as written, then the steps still to run. Change "
                "only those: a fix to what a done step built is a new step with new criterion IDs. Expectations describe "
                "the base the next step begins from, which holds the done steps' changes, so restate theirs (absent "
                "becomes works):",
                *(_nav()._done_row_text(row) for row in rows)]
    if stage != "test-spec" or workitem is None:
        return []
    _action, plan = _nav().test_loop._step_plan(state, workitem)
    done = _nav().planning_revision.done_rows(plan)
    sent = _nav()._sent_back_results(state, stage, workitem) if done else None
    if sent is None or sent.spec_before is None:
        return []
    steps = plan.get("steps") or []
    done_ids = {str(row.get("id")) for row in steps[:done]}
    frozen = [str(case.get("id")) for case in state["accepted"][sent.spec_before].get("test_cases") or ()
              if isinstance(case, Mapping) and _nav().iteration.case_step(str(case.get("criterion")), steps) in done_ids]
    if not frozen:
        return []
    return ["Fix forward: " + ", ".join(frozen) + (" is" if len(frozen) == 1 else " are") + " due at done steps ("
            + ", ".join(sorted(done_ids)) + ") and stay exactly as in your previous result; a new check of that "
            "behaviour is a new case, with a new criterion, for a step still to run."]


def _outer_revisit_lines(state: Mapping[str, Any], stage: str) -> list[str]:
    """The head lines of an OUTER stage that a later stage sent the run back to (S1.5): why it is back, its previous
    accepted result, and the rule to amend it.  None once the stage has an accepted result after the send-back.

    A recorded send-back always has its row, and its target an earlier accepted result, in the append-only history; a
    state without them did not come through the gate, so it is refused rather than rendered without them.
    """
    if not state["revisions"].get(stage):
        return []
    history = state["history"]
    sends = [index for index, row in enumerate(history)
             if row["outcome"] == "send-back" and _nav().stage_spec.OUTER_SEND_BACK_TO.get(row["stage"]) == stage]
    _nav()._need(sends, stage + " records a send-back but no send-back result")
    latest = sends[-1]
    if any(row["stage"] == stage and row["outcome"] == "done" for row in history[latest + 1:]):
        return []
    earlier = [row["action"] for row in history[:latest] if row["stage"] == stage and row["outcome"] == "done"]
    _nav()._need(earlier, "the run was sent back to " + stage + " without an earlier accepted " + stage + " result")
    row = history[latest]
    summary = " ".join(_nav()._bounded_packet_text(str(state["accepted"][row["action"]].get("summary", "")),
                                            limit=_nav().REVISIT_SUMMARY).split())
    return [
        f"Revisit: {row['stage']} sent the run back to {stage} (send-back "
        f"{state['revisions'][stage]}). Why (its summary, untrusted): \"{summary}\" Evidence: RUN/results/"
        + row["action"] + ".md.",
        "Your previous accepted " + stage + " result: RUN/results/" + earlier[-1] + ".md (accepted host report, "
        "untrusted; revalidate what you carry over).",
        "Amend it: carry over as written what the send-back result does not touch, change or add only what it requires, "
        "and submit the whole amended result; the stages after " + stage + " then run again.",
    ]


def _answered_lines(root: Path, state: Mapping[str, Any]) -> list[str]:
    """After a resume, the user's recorded reply to the wait this stage last blocked on (the stage's own input: P1).

    A reply to steps a person took (``present``) may answer only some of the cases asked.  In the reviewed run the
    person answered "It loads and I can play it", left the itemized cases unconfirmed, and the stage blocked again on
    the same ask (packet review 2026-10-17, F X-1, F-18); the last line says what such a reply settles and when
    blocking again is right.
    """
    history = state.get("history") or ()
    if not history or history[-1].get("outcome") != "blocked":
        return []
    action = history[-1]["action"]
    wait = state["accepted"].get(action, {}).get("awaiting")
    if not isinstance(wait, Mapping):
        return []
    path = root / _nav().decision_path(action)
    try:
        decision = _nav().store.read_record(path)
    except Exception:  # noqa: BLE001 - a missing record renders as no reply
        return []
    lines = ["", "The user's reply to the question this stage waited on (" + str(path) + "):",
             "  Asked: " + _nav()._bounded_packet_text(str(decision.get("asked", "")), limit=2000),
             "  Reply: " + _nav()._bounded_packet_text(str(decision.get("reply", "")), limit=4000),
             "Act on this reply; it is the user's decision, recorded verbatim."]
    if wait.get("kind") == "present":
        where = ("an open item in `assumptions` (due_stage handoff, the reply quoted in its reason)"
                 if history[-1]["stage"] in _nav().assumptions.OPEN_ITEM_STAGES else "not-run in `summary`, the reply quoted")
        marked = state.get("delivery_contract_version") == _nav().consumer_delivery.DELIVERY_CONTRACT_VERSION
        lines.append("Cases the reply leaves unanswered: record each as " + where + " and continue with the rest of "
                     "this stage; block again only if the reply answers none of the asked cases"
                     + (", or a required delivery obligation still has no passed observation (ask then for only its "
                        "unanswered lines)" if marked else "") + ".")
    return lines


def _awaiting_text(wait: Mapping[str, Any]) -> str:
    if wait["kind"] == "answer":
        text = wait["question"]
        if wait.get("options"):
            text += " (" + " / ".join(wait["options"]) + ")"
        return text
    if wait["kind"] == "service":
        return wait["service"] + " is back when this read-only check exits 0: " + wait["check"] + "."
    return " ".join(str(number) + ". " + step for number, step in enumerate(wait["steps"], 1)) + (
        " Then report: " + wait["report"])


def _result_shape_problem(value: Mapping[str, Any]) -> str | None:
    """Why a submitted block is not a result object, with the exact correction; None when it has both fields.

    The commonest wrong block copies the stored record under results/, which wraps the result in action and
    result keys; the correction for that names the keys to delete and says what moves up.
    """
    missing = [name for name in ("outcome", "summary") if name not in value]
    if not missing:
        return None
    inner = value.get("result")
    if isinstance(inner, Mapping) and {"outcome", "summary"} <= set(inner):
        wrapper = ", ".join(sorted(value))
        return (f"result requires outcome and summary: the shiploop-state block is a stored-record wrapper "
                f"(top-level keys: {wrapper}), not the result "
                "object. Move the fields of \"result\" (outcome, summary, evidence_refs, ...) up to the top level "
                f"and delete the keys {wrapper}; the files under results/ use that wrapper, a submitted result "
                "does not. Then run the same callback again")
    adds = {"outcome": '"outcome": "done" (or blocked, send-back, add-work where the stage allows it)',
            "summary": '"summary": "<what this step established>"'}
    found = ", ".join(sorted(value)[:8]) or "none"
    return ("result requires outcome and summary: the result is missing " + " and ".join('"' + name + '"' for name in missing)
            + f" (top-level keys found: {found}). The block must carry outcome and summary at its top level, as "
            "the packet's Result template does: add " + " and ".join(adds[name] for name in missing)
            + ", then run the same callback again")


def _check_result_shape(value: Any) -> None:
    """Require a submitted result to be a Mapping with top-level outcome and summary."""
    _nav()._need(isinstance(value, Mapping), "result must be an object")
    problem = _nav()._result_shape_problem(value)
    _nav()._need(problem is None, problem or "")


def _canonical_result(
    value: Any, *, stage: str, delivery_contract: bool = False, spec_hint: str = ""
) -> dict[str, Any]:
    """Validate a submitted stage result and return its canonical form as a new ``dict``. The ``value`` must be a
    mapping with only keys from ``_RESULT_KEYS``, a ``summary`` and an ``outcome`` of ``done``, ``blocked``,
    ``send-back``, ``add-work`` or ``reconcile``, where some outcomes are limited by ``stage``. Optional
    fields such as ``work_items``, ``criteria`` or ``awaiting`` are accepted only at the stages and outcomes
    that own them. ``delivery_assessment`` needs ``delivery_contract`` true. ``spec_hint``
    (``expectations.requirement_ids_text``) is the line a test-spec shape refusal about ``requirement`` ends with.
    Raises ``NavigatorError`` with a correction message on a violation.
    """
    _nav()._check_result_shape(value)
    keys = set(value)
    _nav()._need("blocked_by" not in keys,
          "blocked_by is retired: " + _nav().BLOCKED_RULE + ". Replace blocked_by with awaiting and run the same callback again")
    unsupported = sorted(keys - _nav()._RESULT_KEYS)
    _nav()._need(not unsupported,
          "result has unsupported fields: " + ", ".join(unsupported) + ". Delete them and run the same callback again; a "
          "result carries only: " + ", ".join(sorted(_nav()._RESULT_KEYS)))
    outcome = value.get("outcome")
    _nav()._need(outcome in ("done", "blocked", "send-back", "add-work", "reconcile"),
          "result outcome must be one of " + ", ".join(_nav().stage_spec.stage(stage).outcomes) + " at " + stage
          + " (the four outcomes are done, blocked, send-back and add-work; revise, replan and repeat are retired)")
    if outcome in ("send-back", "add-work"):
        _nav()._need(outcome in _nav().stage_spec.stage(stage).outcomes,
              (outcome + " sends a result back to the stage that wrote the wrong record and is allowed only at the "
               "INNER stages from test-spec to document (to " + _nav().stage_spec.SEND_BACK_TO + "), at system-test (to "
               "system-test-author) and at release-verify (to release-plan)" if outcome == "send-back" else
               outcome + " adds corrective work items and is allowed only at the OUTER stages")
              + "; report " + " or ".join(_nav().stage_spec.stage(stage).outcomes) + " instead")
    if outcome in ("blocked", "send-back", "add-work"):
        stray = [field for field in _nav()._DONE_ONLY_FIELDS if field in value
                 and not (field == "work_items" and outcome == "add-work")]
        _nav()._need(not stray,
              f"a {outcome} result does not carry {', '.join(stray)}: those fields belong to a done result. "
              f"Delete {'it' if len(stray) == 1 else 'them'} from the result and run the same callback "
              "again, keeping outcome, summary, headline and evidence_refs"
              + (" and awaiting" if outcome == "blocked" else "")
              + (" and work_items" if outcome == "add-work" else ""))
    if outcome == "reconcile":
        _nav()._need(stage == "plan" and set(value) - {"headline"} == {
            "outcome", "summary", "evidence_refs", "reconciliation_target",
        }, "reconcile is allowed only as the exact plan result")
    else:
        _nav()._need("reconciliation_target" not in value,
              "reconciliation_target is allowed only with a reconcile result")
    if "headline" in value:
        headline = _nav()._text(value["headline"], "result headline")
        _nav()._need(headline != _nav().HEADLINE_PLACEHOLDER,
              "headline still holds the template placeholder; write one line for the user saying "
              "what this step established")
        _nav()._need("\n" not in headline, "headline must be one line: the run narrative shows it as one display line")
    if outcome == "add-work":
        _nav()._need(stage in _nav().guidance.OUTER and "work_items" in value,
              "add-work requires corrective work_items at an outer stage")
    if outcome == "blocked":
        _nav()._need("awaiting" in value, _nav().BLOCKED_RULE)
    result: dict[str, Any] = {
        "outcome": outcome,
        "summary": _nav()._text(value.get("summary"), "result summary"),
    }
    _nav()._need(" ".join(result["summary"].split()) not in _nav()._summary_placeholders(),
          "summary still holds the template placeholder; write what the placeholder asks for")
    if "headline" in value:
        result["headline"] = value["headline"].strip()
    refs = value.get("evidence_refs", [])
    _nav()._need(isinstance(refs, list), "evidence_refs must be a list")
    _nav()._need(_nav().EVIDENCE_PLACEHOLDER not in refs,
          "evidence_refs still holds the template placeholder; list the absolute path of each "
          "file this stage wrote or of the check output it recorded")
    result["evidence_refs"] = [
        _nav()._text(reference, "evidence reference") for reference in refs
    ]
    if outcome == "reconcile":
        target = value.get("reconciliation_target")
        _nav()._need(target in _nav().planning_revision.RECONCILIATION_TARGETS,
              "reconciliation_target is invalid")
        result["reconciliation_target"] = target
    if "work_items" in value:
        _nav()._need(stage in ("plan", "reflect-and-revise") or outcome == "add-work",
              "work_items are allowed only at plan or reflect-and-revise, or on an add-work result")
        _nav()._need(outcome in ("done", "add-work"), "work_items require done or add-work")
        result["work_items"] = _nav()._normalise_work_items(
            value["work_items"], allow_empty=stage == "reflect-and-revise"
        )
    for field, owner in _nav().RECORDED_COMMANDS.items():
        if field not in value and field + "_na" not in value:
            continue
        _nav()._need(stage == owner and outcome == "done",
              f"{field} are allowed only on a done {owner} result")
        _nav()._need(field in value, f"{field}_na needs an empty {field} list")
        try:
            result[field] = _nav().test_loop.normalise_commands(value[field])
        except _nav().test_loop.TestLoopError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
        # Only the step plan lists criteria, so only its commands can name them.
        _nav()._need(field == "test_commands" or not any("criteria" in row for row in result[field]),
              f"{field} cannot name criteria; only the step plan's test_commands confirm its criteria")
        if result[field]:
            _nav()._need(field + "_na" not in value, f"{field}_na is only for an empty {field} list")
        else:
            _nav()._need(field + "_na" in value, f"an empty {field} list needs {field}_na with the reason")
            result[field + "_na"] = _nav()._text(value[field + "_na"], field + "_na")
    if "criteria" in value:
        _nav()._need(stage == "step-plan" and outcome == "done", "criteria are allowed only on a done step-plan result")
        result["criteria"] = _nav()._normalise_criteria(value["criteria"], result.get("test_commands") or [])
    if "steps" in value:
        _nav()._need(stage == "step-plan" and outcome == "done", "steps are allowed only on a done step-plan result")
        result["steps"] = _nav()._normalise_steps(value["steps"])
    if "awaiting" in value:
        _nav()._need(outcome == "blocked", "awaiting is allowed only on a blocked result")
        result["awaiting"] = _nav()._normalise_awaiting(value["awaiting"])
    if "paths" in value:
        _nav()._need(stage == "step-plan" and outcome == "done", "paths are allowed only on a done step-plan result")
        try:
            result["paths"] = _nav().item_scope.normalise_paths(value["paths"])
        except _nav().item_scope.ItemScopeError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if "consumer_entry" in value:
        _nav()._need(stage == "release-plan" and outcome == "done",
              "consumer_entry is allowed only on a done release-plan result")
        entry = value["consumer_entry"]
        _nav()._need(isinstance(entry, Mapping) and set(entry) == {"how", "sources"},
              "consumer_entry has how and sources")
        try:
            sources = _nav().item_scope.normalise_paths(entry["sources"])
        except _nav().item_scope.ItemScopeError as exc:
            raise _nav().NavigatorError("consumer_entry sources: " + str(exc)) from exc
        result["consumer_entry"] = {"how": _nav()._text(entry["how"], "consumer_entry how"), "sources": sources}
    # Shapes only (owner decisions 2026-10-10): what each entry means is checked at the CLI gates by the module that
    # owns it, because validate() re-canonicalises every accepted result on load.
    for key, owners, outcomes, shape in _nav()._RECORD_FIELDS:
        # An empty list asserts nothing: it is the field left out (17 refusals in 16 runs, stage-prompt review 2026-10-31).
        if key in value and value[key] != []:
            _nav()._need(stage in owners and outcome in outcomes,
                  key + " is allowed only on a " + " or ".join(outcomes) + " " + " or ".join(owners) + " result")
            result[key] = _nav()._records(value[key], key, shape)
    if "expectations" in value:
        _nav()._need(stage == "step-plan" and outcome == "done", "expectations are allowed only on a done step-plan result")
        try:
            result["expectations"] = _nav().expectations.normalise_expectations(value["expectations"])
        except _nav().expectations.ExpectationError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if "failed_expectations" in value:
        _nav()._need(stage == "validate-existing" and outcome == "send-back",
              "failed_expectations are allowed only on a send-back validate-existing result")
        try:
            result["failed_expectations"] = _nav().expectations.normalise_failed_expectations(value["failed_expectations"])
        except _nav().expectations.ExpectationError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if _nav().test_loop.ADDED_TESTS in value:
        # Shape only; the CLI gate checks each command is one the step plan recorded (``_check_added_tests``).
        _nav()._need(stage in ("test", _nav().item_scope.DOCUMENT_STAGE) and outcome == "done",
              "added_tests is allowed only on a done test or document result")
        rows = _nav()._records(value[_nav().test_loop.ADDED_TESTS], _nav().test_loop.ADDED_TESTS, ("id", "command"))
        _nav()._need(all("\n" not in row["id"] for row in rows), "an added_tests id is one line: the start of the test's "
              "printed title, for example TC-3 (a)")
        result[_nav().test_loop.ADDED_TESTS] = [{"id": row["id"].strip(), "command": row["command"].strip()} for row in rows]
    if "test_findings" in value:
        _nav()._need(stage == "test" and outcome == "done", "test_findings is allowed only on a done test result")
        raw_findings = value["test_findings"]
        _nav()._need(isinstance(raw_findings, list),
              'test_findings is [{"id", "finding", "evidence", "impact": "none"|"local"|"amend-remaining"|"system-test", '
              '"next_step"}]')
        findings_out: list[dict[str, Any]] = []
        seen_f: set[str] = set()
        impacts = ("none", "local", "amend-remaining", "system-test")
        for idx, entry in enumerate(raw_findings):
            _nav()._need(isinstance(entry, Mapping), f"test_findings[{idx}] must be an object")
            ident = entry.get("id")
            _nav()._need(isinstance(ident, str) and _nav().assumptions._ID.fullmatch(ident) is not None,
                  f"test_findings[{idx}].id must be a short identifier such as TF1")
            _nav()._need(ident not in seen_f, f"test_findings id {ident} is listed twice")
            seen_f.add(ident)
            impact = entry.get("impact")
            _nav()._need(impact in impacts,
                  f"test_findings {ident}.impact must be one of {', '.join(impacts)}")
            findings_out.append({
                "id": ident,
                "finding": _nav()._text(entry.get("finding"), f"test_findings {ident}.finding"),
                "evidence": _nav()._text(entry.get("evidence"), f"test_findings {ident}.evidence"),
                "impact": impact,
                "next_step": _nav()._text(entry.get("next_step"), f"test_findings {ident}.next_step"),
            })
        result["test_findings"] = findings_out
    if "replan_remaining" in value:
        _nav()._need(stage == _nav().item_scope.DOCUMENT_STAGE and outcome == "done",
              "replan_remaining is allowed only on a done document result")
        rp = value["replan_remaining"]
        _nav()._need(isinstance(rp, Mapping) and set(rp) <= {"reason", "affects"},
              'replan_remaining is {"reason": "<why remaining steps must be amended>", "affects": ["S2", ...]}')
        affects = rp.get("affects")
        _nav()._need(isinstance(affects, list) and bool(affects),
              'replan_remaining.affects must be a nonempty list of step or requirement IDs')
        result["replan_remaining"] = {
            "reason": _nav()._text(rp.get("reason"), "replan_remaining.reason"),
            "affects": [_nav()._text(item, "replan_remaining.affects entry") for item in affects],
        }
    for key in ("check_na", "minimum_na"):
        if key in value:
            _nav()._need(stage == "step-plan" and outcome == "done", key + " is allowed only on a done step-plan result")
            result[key] = _nav()._text(value[key], key)
    if "skill" in value:
        _nav()._need(stage == "reflect-and-revise" and outcome == "done", "skill is allowed only on a done reflect-and-revise result")
        _nav()._need(isinstance(value["skill"], Mapping) and value["skill"].get("decision") in _nav()._SKILL_DECISIONS,
              "skill is {\"decision\": \"none\" | \"reuse\" | \"update\" | \"create\", \"reason\": \"...\", ...}")
        result["skill"] = json.loads(json.dumps(value["skill"]))
    if "concerns" in value:
        # Shape only (the concern map, build plan S2.2); the CLI gates check that it is complete for the queue or item.
        _nav()._need(stage in ("plan", "step-plan") and outcome == "done", "concerns are allowed only on a done plan or "
              "step-plan result")
        try:
            result["concerns"] = (_nav().concerns.canonical_plan(value["concerns"]) if stage == "plan"
                                  else _nav().concerns.canonical_step_plan(value["concerns"]))
        except _nav().concerns.ConcernError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    # Shape only (the test layers, run-5 batch F1/F3); the CLI gate applies each field's rule.  A step plan's test_layers
    # are the item's own rows.
    for key, stages in (("test_layers", ("test-strategy", "step-plan")), ("test_layers_na", ("test-strategy",)),
                        ("targets", ("test-strategy", "step-plan")), ("harness_runs", ("prepare",)),
                        ("mutant_dispositions", ("test",))):
        if key in value:
            _nav()._need(stage in stages and outcome == "done", key + " is allowed only on a done " + " or ".join(stages)
                  + " result")
    if "mutant_dispositions" in value:
        try:
            result["mutant_dispositions"] = _nav().mutation.canonical_dispositions(value["mutant_dispositions"])
        except _nav().mutation.DispositionError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    try:
        if "test_layers" in value:
            result["test_layers"] = _nav().layers.canonical_rows(value["test_layers"])
        if "targets" in value:
            result["targets"] = _nav().layers.canonical_targets(value["targets"])
        if "harness_runs" in value:
            result["harness_runs"] = _nav().layers.check_harness_runs(None, value["harness_runs"])
    except _nav().layers.LayerError as exc:
        raise _nav().NavigatorError(str(exc)) from exc
    if "test_layers_na" in value:
        result["test_layers_na"] = _nav()._text(value["test_layers_na"], "test_layers_na")
    if "lint_waivers" in value:
        _nav()._need(stage in _nav().lint.GATE_STAGES and outcome == "done",
              "lint_waivers are allowed only on a done " + ", ".join(_nav().lint.GATE_STAGES) + " result")
        result["lint_waivers"] = _nav()._normalise_lint_waivers(value["lint_waivers"])
    if "choices" in value:
        result["choices"] = _nav()._normalise_choices(value["choices"], stage)
    if "assumptions" in value:
        _nav()._need(stage in _nav().assumptions.STAGES and outcome == "done",
              "assumptions are allowed only on a done " + ", ".join(sorted(_nav().assumptions.STAGES)) + " result; at this "
              "stage state an assumption (the default taken, the alternatives and why) in the summary, and remove the "
              "assumptions field")
        try:
            result["assumptions"] = _nav().assumptions.canonical(value["assumptions"], stage)
        except _nav().assumptions.AssumptionError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if "primary" in value:
        # Shape only (run-5 batch F6): the IDs and their entries in the living spec are checked at the CLI gates.
        _nav()._need(stage == _nav().primary.STAGE and outcome == "done", "primary is allowed only on a done spec result")
        try:
            result["primary"] = _nav().primary.canonical(value["primary"])
        except _nav().primary.PrimaryError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if "defaults" in value:
        # Shape only, like follow_on: the exact fields and the requirement each names are checked at the CLI gates.
        _nav()._need(stage in _nav().defaults.STAGES and outcome == "done", "defaults is allowed only on a done spec result")
        try:
            result["defaults"] = _nav().defaults.canonical(value["defaults"])
        except _nav().defaults.DefaultsError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if _nav().needed_inputs.FIELD in value:
        # Shape only, like defaults: the exact row keys, the request's sentences and the settling are checked at the
        # CLI gates (``_check_submitted_needed_inputs``).
        _nav()._need(stage in _nav().needed_inputs.STAGES and outcome == "done",
                     "needed_inputs is allowed only on a done discovery result")
        try:
            result[_nav().needed_inputs.FIELD] = _nav().needed_inputs.canonical(value[_nav().needed_inputs.FIELD])
        except _nav().needed_inputs.NeededInputsError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if _nav().owner_notes.FIELD in value:
        # Shape only, on a done result of any producer stage (a done-only field): the rows owed and their content are
        # checked when the result is admitted (``owner_notes.faults``), so a stored result reloads without a note file.
        try:
            result[_nav().owner_notes.FIELD] = _nav().owner_notes.canonical(value[_nav().owner_notes.FIELD])
        except _nav().owner_notes.NoteError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    for key in ("question_categories", "questions"):
        if key in value:
            # Shape only (intake duty 9): the CLI gate checks the ledger (``_check_intake_questions``). Kept whole, so the
            # stages after intake read it in intake's result; a first build dropped it here, and the first live run's
            # ledger (2026-10-31: 11 categories, 3 questions) was lost from its stored result.
            _nav()._need(stage == "intake" and outcome == "done", key + " is allowed only on a done intake result")
            _nav()._need(isinstance(value[key], list), key + " is a list")
            result[key] = json.loads(json.dumps(value[key]))
    if "unverified" in value:
        # Shape only: the exact fields, the placeholder and the due stage are checked at the CLI gates, because
        # validate() re-canonicalises every accepted result on load and an edit of the field set must not refuse a saved run.
        _nav()._need((stage in _nav().unverified.STAGES or stage in _nav().unverified.due_stages()) and outcome == "done",
              "unverified is allowed only on a done result of " + ", ".join(sorted(_nav().unverified.STAGES))
              + " or a later stage that restates it")
        try:
            result["unverified"] = _nav().unverified.canonical(value["unverified"])
        except _nav().unverified.UnverifiedError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if "settled" in value:
        _nav()._need((stage in _nav().unverified.STAGES or stage in _nav().unverified.due_stages()) and outcome == "done",
              "settled is allowed only on a done product-acceptance or later result")
        result["settled"] = _nav().unverified.canonical_settled(value["settled"])
    if "follow_on" in value:
        # Shape only, like unverified: the exact fields, the class and the sources are checked at the CLI gates.
        _nav()._need(stage in _nav().follow_on.STAGES and outcome == "done", "follow_on is allowed only on a done handoff result")
        try:
            result["follow_on"] = _nav().follow_on.canonical(value["follow_on"])
        except _nav().follow_on.FollowOnError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if "delivery_assessment" in value:
        _nav()._need(delivery_contract,
              "delivery_assessment requires an opt-in delivery-contract navigator run")
        try:
            result["delivery_assessment"] = _nav().consumer_delivery.canonical_assessment(
                value["delivery_assessment"]
            )
        except _nav().consumer_delivery.ConsumerDeliveryError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    _nav()._canonical_handoff(value, stage, outcome, result, spec_hint)
    return result


def _canonical_handoff(value: Mapping[str, Any], stage: str, outcome: str, result: dict[str, Any],
                       spec_hint: str = "") -> None:
    """Shapes only of the hand-off fields (owner decisions 2026-10-10: meaning is checked at the CLI gates)."""
    for key, owner in _nav().HANDOFF_FIELDS.items():
        if key in value:
            _nav()._need(stage == owner and outcome == "done", key + " is allowed only on a done " + owner + " result: "
                  "delete it" + _nav()._SHAPE_TAIL)
    if "follows" in value:
        follows = value["follows"]
        _nav()._need(isinstance(follows, list) and all(isinstance(ident, str) and _FOLLOWS_ENTRY_ID.fullmatch(ident) for ident in follows),
              'follows is a list of the R-<n> and AD-<n> (or NFR-<n>) IDs this item follows, such as ["R-3", "AD-2"] ([] when none)'
              + _nav()._SHAPE_TAIL)
        _nav()._need(len(set(follows)) == len(follows), "follows lists an ID twice" + _nav()._SHAPE_TAIL)
        result["follows"] = list(follows)
    if "test_cases" in value:
        try:
            result["test_cases"] = _nav().expectations.normalise_test_cases(value["test_cases"], spec_hint)
        except _nav().expectations.ExpectationError as exc:
            raise _nav().NavigatorError(str(exc)) from exc
    if "lessons" in value:
        lessons = value["lessons"]
        names = [key for key, _ in _nav().knowledge.LESSON_FIELDS]
        _nav()._need(isinstance(lessons, Mapping) and set(lessons) == set(names),
              "lessons has exactly " + ", ".join(names) + ': {"learned": "...", "considerations": "...", '
              '"open_next": "..."}' + _nav()._SHAPE_TAIL)
        for key in names:
            _nav()._need(isinstance(lessons[key], str) and bool(lessons[key].strip()),
                  "lessons." + key + " must be nonblank text (\"none\" only when true)" + _nav()._SHAPE_TAIL)
        result["lessons"] = {key: lessons[key] for key in names}
    if "knowledge" in value:
        record = value["knowledge"]
        _nav()._need(isinstance(record, Mapping) and set(record) == set(_nav().KNOWLEDGE_RECORD),
              "knowledge has exactly " + ", ".join(_nav().KNOWLEDGE_RECORD) + ': {"spec": "...", "architecture": "...", '
              '"environment": "..."}, one per living file' + _nav()._SHAPE_TAIL)
        for key in _nav().KNOWLEDGE_RECORD:
            _nav()._need(isinstance(record[key], str) and bool(record[key].strip()),
                  "knowledge." + key + " must be nonblank text: what this step changed in it, or why nothing"
                  + _nav()._SHAPE_TAIL)
        result["knowledge"] = {key: " ".join(record[key].split()) for key in _nav().KNOWLEDGE_RECORD}
    if "not_covered" in value:
        rows = value["not_covered"]
        _nav()._need(isinstance(rows, list) and all(
            isinstance(row, Mapping) and set(row) == {"behaviour", "reason"}
            and all(isinstance(row[key], str) and row[key].strip() for key in row) for row in rows),
              'not_covered is [{"behaviour": "<what this step added that no test case covers>", "reason": "<why>"}], '
              "each nonblank, or []" + _nav()._SHAPE_TAIL)
        result["not_covered"] = [{"behaviour": row["behaviour"], "reason": row["reason"]} for row in rows]
    for key in _nav().STEP_NOTES:
        if key in value:
            rows = value[key]
            _nav()._need(isinstance(rows, list) and rows and all(isinstance(row, str) and row.strip() for row in rows),
                  key + ' is a list of nonblank lines, ["none"] when there is nothing to record' + _nav()._SHAPE_TAIL)
            result[key] = [" ".join(row.split()) for row in rows]
    if "learned_from" in value:
        commits = value["learned_from"]
        _nav()._need(isinstance(commits, list) and all(isinstance(ident, str) and _nav()._COMMIT_ID.fullmatch(ident.strip())
                                                for ident in commits),
              'learned_from is a list of the commit IDs whose learnings this step used, such as ["1a2b3c4"] ([] when '
              "none)" + _nav()._SHAPE_TAIL)
        result["learned_from"] = [ident.strip() for ident in commits]
