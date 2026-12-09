"""Handoff readiness gates, field-file exports, layers/concerns checks, and step scoping."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

if TYPE_CHECKING:
    import shiploop_fields as fields


_NAV = None


def _nav():
    if _NAV is not None:
        return _NAV
    import shiploop_navigator as nav
    return nav

_SCOPE_ENTRY_ID = re.compile(r"\b(?:R|NFR|AD)-\d+\b")


def _is_new_terminal_handoff(before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Whether this transition newly accepts the final handoff as done."""
    rows = after["history"][len(before["history"]):]
    return (before.get("status") == "active" and before.get("stage") == "handoff"
            and after.get("status") == "done" and after.get("stage") == "done"
            and len(rows) == 1 and rows[0]["stage"] == "handoff" and rows[0]["outcome"] == "done")


def _check_submitted_evidence(result: Any, own_receipt: Path | None = None, *, count: bool = True) -> None:
    """Refuse a submitted result that cites a local file that does not exist.

    Runs at the CLI gates only (history is revalidated on every load, and a
    file may later be removed).  Only absolute local paths are checked, after
    dropping a ``#anchor`` or ``:line`` suffix; URLs and other locators pass.
    An existing file is not proof of anything: test evidence is ShipLoop's
    own test-run record.

    ``own_receipt`` is this action's loop receipt, which the result template prefills: a result other than done may
    keep it before the loop wrote it (the loop checks accept blocked without a receipt), and so may a
    check (``count`` False) made from inside the still-running loop; done still needs it, through the loop's own terminal
    check.  The live hello run on 13d278dd (2026-10-11) was told "Write the file" for it, an invitation to forge it.
    """
    if not isinstance(result, Mapping):
        return
    missing = []
    refs = list(result.get("evidence_refs") or ())
    for row in result.get("settled", []) if isinstance(result.get("settled", []), list) else ():
        if isinstance(row, Mapping) and isinstance(row.get("evidence_refs"), list):
            refs.extend(row["evidence_refs"])
    for ref in refs:
        if not isinstance(ref, str) or not ref.startswith("/"):
            continue
        path = _nav().assumptions.local_evidence_path(ref)
        # The prefilled receipt is the runtime's to write, never the model's: before the loop ends (any outcome but
        # done, or a check from inside the loop) it may not exist yet.
        if (own_receipt is not None and (result.get("outcome") != "done" or not count)
                and str(path) == str(own_receipt)):
            continue
        if not path.exists():
            missing.append(ref)
    _nav()._need(not missing, "evidence_refs cite files that do not exist: " + ", ".join(missing[:5])
          + ("" if len(missing) <= 5 else f" (and {len(missing) - 5} more)")
          + ". Write the file or remove the reference.")


def _plan_concerns(state: Mapping[str, Any]) -> Mapping[str, Any]:
    """The current plan result's concern map ({} when the plan wrote none)."""
    action = _nav().planning_revision.current_actions(state).get((None, "plan"))
    plan = (state.get("accepted") or {}).get(action) if action else None
    return (plan or {}).get("concerns") or {}


def _test_strategy_result(state: Mapping[str, Any]) -> Mapping[str, Any]:
    """The current accepted test-strategy result ({} before one is accepted)."""
    action = _nav().planning_revision.current_actions(state).get((None, "test-strategy"))
    found = (state.get("accepted") or {}).get(action) if action else None
    return found if isinstance(found, Mapping) else {}


def _test_strategy_layers(state: Mapping[str, Any]) -> tuple[list[Any] | None, list[Any] | None]:
    """The current test-strategy result's ``test_layers`` and ``targets`` (None when it recorded neither)."""
    found = _nav()._test_strategy_result(state)
    return found.get("test_layers"), found.get("targets")


def _merge_layer_rows(base_rows: Sequence[Any] | None, own_rows: Sequence[Any] | None) -> list[Any]:
    """Merge ``base_rows`` and ``own_rows`` of ``test_layers``; a matching ``(code, layer)`` in ``own_rows`` replaces
    the earlier row in place while preserving order, and new rows append."""
    merged: list[Any] = [dict(row) for row in base_rows or () if isinstance(row, Mapping)]
    index = {(row.get("code"), row.get("layer")): idx for idx, row in enumerate(merged)}
    for row in own_rows or ():
        if not isinstance(row, Mapping):
            continue
        key = (row.get("code"), row.get("layer"))
        if key in index:
            merged[index[key]] = dict(row)
        else:
            index[key] = len(merged)
            merged.append(dict(row))
    return merged


def _merge_target_rows(base_targets: Sequence[Any] | None, own_targets: Sequence[Any] | None) -> list[Any]:
    """Merge ``targets`` rows by ``target`` name (latest row wins)."""
    merged: list[Any] = [dict(row) for row in base_targets or () if isinstance(row, Mapping)]
    index = {str(row.get("target")): idx for idx, row in enumerate(merged) if row.get("target")}
    for row in own_targets or ():
        if not isinstance(row, Mapping) or not row.get("target"):
            continue
        name = str(row["target"])
        if name in index:
            merged[index[name]] = dict(row)
        else:
            index[name] = len(merged)
            merged.append(dict(row))
    return merged


def _test_layers(state: Mapping[str, Any], work_item: str | None) -> tuple[list[Any], list[Any]]:
    """The run's merged ``test_layers`` and merged ``targets`` (``test-strategy`` + ``step-plan`` updates)."""
    rows, _targets = _nav()._test_strategy_layers(state)
    action = _nav().planning_revision.current_actions(state).get((work_item, "step-plan")) if work_item else None
    plan = (state.get("accepted") or {}).get(action) if action else None
    own = plan.get("test_layers") if isinstance(plan, Mapping) else None
    return _nav()._merge_layer_rows(rows, own), list(_nav().test_loop._all_targets(state))


def _layer_lines(state: Mapping[str, Any], work_item: str | None) -> fields.Shown:
    """The Test layers and Test targets lines a packet prints (``_test_layers``), whole within ``layers.LINES_PRINT``;
    past it, the lines that fit and RUN/fields/<action>-test-layers.md, where <action> is the item's step plan when it
    adds rows of its own and test-strategy otherwise."""
    lines = _nav().layers.packet_lines(*_nav()._test_layers(state, work_item))
    current = _nav().planning_revision.current_actions(state)
    plan = current.get((work_item, "step-plan")) if work_item else None
    own = ((state.get("accepted") or {}).get(plan) or {}).get("test_layers") if plan else None
    action = plan if own else current.get((None, "test-strategy"))
    if not lines or action is None:
        return _nav().fields.Shown(lines, None)
    return _nav().fields.block(lines, len("\n".join(lines)), _nav().layers.LINES_PRINT, action, "test-layers", header=1)


def _concern_lines(state: Mapping[str, Any], work_item: str) -> fields.Shown:
    """The step-plan packet's concern rows for ``work_item`` (``concerns.packet_lines``), whole while the rows fit
    ``concerns.ROWS_PRINT``; past it, the rows that fit and RUN/fields/<plan action>-<item>-concerns.md."""
    lines = _nav().concerns.packet_lines(_nav()._plan_concerns(state), work_item)
    action = _nav().planning_revision.current_actions(state).get((None, "plan"))
    if not lines or action is None:
        return _nav().fields.Shown(lines, None)
    return _nav().fields.block(lines, len("\n".join(lines[1:])), _nav().concerns.ROWS_PRINT, action, work_item + "-concerns", header=1)


def _default_rows(state: Mapping[str, Any]) -> fields.Shown:
    """The rows of the spec's ``defaults`` as the packet of the stage after the spec prints them
    (``defaults.row_lines``), whole while they fit ``defaults.ROWS_PRINT``; past it, the rows that fit and
    RUN/fields/<spec action>-defaults.md, which holds every row whole."""
    entries = _nav().defaults.recorded(state)
    action = _nav().planning_revision.current_actions(state).get((None, "spec"))
    if not entries or action is None:
        return _nav().fields.Shown([], None)
    lines = _nav().defaults.row_lines(entries)
    return _nav().fields.block(lines, len("\n".join(lines)), _nav().defaults.ROWS_PRINT, action, "defaults")


def field_files(state: Mapping[str, Any]) -> dict[str, str]:
    """The RUN/fields files the current action's packet and Improve handoff name: each model-written field that a
    required block prints cut, whole (``shiploop_fields``).  Derived from state alone: ``emit`` writes each one whose
    text differs before it prints, so the file a packet names exists whenever its packet does."""
    item = _nav()._current_work_item(state)
    shown = [_nav()._layer_lines(state, item), *([_nav()._concern_lines(state, item)] if item is not None else [])]
    if state["status"] == "active" and _nav().defaults.shows(state, _nav()._active_cursor(state)[0]):
        shown.append(_nav()._default_rows(state))
    files = dict(found.file for found in shown if found.file)
    files.update(_nav()._step_block_shown(state, item)[1])
    if state["status"] == "active":
        for source in _nav()._concern_handoff_sources(state, _nav()._active_cursor(state)[0]):
            spilled = _nav()._concern_handoff_shown(source).file
            if spilled:
                files[spilled[0]] = spilled[1]
    return files


def write_field_files(root: Path, state: Mapping[str, Any],
                      extra: Mapping[str, str] | None = None) -> None:
    """Write the RUN/fields files that ``field_files`` and render spills derive from state, each only when missing or
    differing: ``emit`` and ``context`` call it before writing the packet file and printing."""
    files = dict(_nav().field_files(state))
    if extra:
        files.update(extra)
    if state.get("status") == "active" and not state.get("active_improve"):
        stage, action, workitem = _nav()._active_cursor(state)
        if stage == "test" and isinstance(action, Mapping) and workitem:
            patch, _why = _nav().item_scope.changed_patch_or_reason(root, str(workitem))
            if patch:
                files["fields/" + str(action["id"]) + "-product-diff.patch"] = patch
    elif state.get("status") == "active" and isinstance(state.get("active_improve"), Mapping):
        # Backfill only missing RUN/fields files for the reviewed producer stage (never overwrite
        # pre-stage inputs that already exist on disk after stage edits updated working-tree files).
        child = state["active_improve"]
        producer_state = dict(state)
        producer_state["active_improve"] = None
        needs_backfill = True
        try:
            producer_packet = _nav().packet_path(root, producer_state)
            if producer_packet.is_file():
                pkt_text = producer_packet.read_text(encoding="utf-8", errors="replace")
                refs = [m.rstrip(".") for m in re.findall(r"RUN/(fields/[A-Za-z0-9._/-]+)", pkt_text)]
                needs_backfill = any(not (Path(root) / rel).is_file() for rel in refs)
        except Exception:  # noqa: BLE001 - fall back to best-effort backfill
            needs_backfill = True
        if needs_backfill:
            try:
                _txt, reviewed_extra = _nav().render_with_fields(None, root, producer_state)
                for rel, text in reviewed_extra.items():
                    if not (Path(root) / rel).is_file():
                        files.setdefault(rel, text)
            except Exception:  # noqa: BLE001 - best-effort backfill for synthetic improve states
                pass
            if child.get("stage") == "test" and child.get("action_id"):
                diff_rel = "fields/" + str(child["action_id"]) + "-product-diff.patch"
                if not (Path(root) / diff_rel).is_file():
                    workitem = _nav()._current_work_item(producer_state)
                    if workitem:
                        patch, _why = _nav().item_scope.changed_patch_or_reason(root, str(workitem))
                        if patch:
                            files.setdefault(diff_rel, patch)
    for relative, text in files.items():
        target = Path(root) / relative
        if target.is_file():
            with open(target, encoding="utf-8", newline="") as handle:   # no newline translation: a CRLF field matches
                if handle.read() == text:
                    continue
        _nav().store.atomic_write_text(target, text)


def _check_submitted_layers(state: Mapping[str, Any], stage: str, result: Any) -> None:
    """The test layers at the CLI gates (run-5 batch F1, F3).

    test-strategy records test_layers (or test_layers_na) and targets: all code has a unit or component row, and neither
    layer is unverified.  Their printed lines have no size gate (owner, 2026-10-28, plan F2): a packet that would print
    them past ``layers.LINES_PRINT`` names their run file instead (``_layer_lines``).  prepare's harness_runs shows each
    prerequisite row's harness running.  A step plan whose paths hold code lists the item's own rows when the run
    recorded none; each criterion says how it is confirmed (``layers.check_confirms``).
    """
    if not isinstance(result, Mapping) or result.get("outcome") != "done" \
            or stage not in ("test-strategy", "prepare", "step-plan"):
        return
    try:
        if stage == "test-strategy":
            _nav()._need(bool(result.get("test_layers")) != ("test_layers_na" in result),
                  "a done test-strategy result lists test_layers: one row per part of the code the run writes and per "
                  "layer, " + _nav().layers.ROW_SHAPE + "; or, only when the run writes no code, test_layers_na with the "
                  "reason instead (never both)")
            _nav()._need("targets" in result, "a done test-strategy result lists targets: where the tests run, "
                  + _nav().layers.TARGET_SHAPE + " ([] when every test runs on the checkout)")
            _nav().layers.check_rows(_nav().layers.canonical_rows(result.get("test_layers", [])))
            _nav().layers.canonical_targets(result["targets"])
            return
        run_rows, targets = _nav()._test_strategy_layers(state)
        if stage == "prepare":
            if any(row.get("status") == "prerequisite" for row in run_rows or ()):
                _nav()._need("harness_runs" in result, "a done prepare result lists harness_runs, one per Test layers row "
                      "marked prerequisite: " + _nav().layers.HARNESS_RUN_SHAPE)
                for row in _nav().layers.check_harness_runs(run_rows, result["harness_runs"]):
                    _nav()._need(Path(row["evidence"]).is_absolute() and Path(row["evidence"]).is_file(),
                          "harness_runs evidence " + row["evidence"] + " is not an existing absolute file: save the "
                          "harness run's output and name that file")
                    _nav().layers.check_harness_output(row, Path(row["evidence"]).read_text(encoding="utf-8", errors="replace"))
            return
        own = _nav().layers.canonical_rows(result.get("test_layers", []))
        if own:
            _nav().layers.check_rows(own)
        own_targets = _nav().layers.canonical_targets(result.get("targets", [])) if "targets" in result else []
        merged_targets = _nav()._merge_target_rows(_nav().test_loop._all_targets(state) or targets, own_targets)
        code = _nav().item_scope.behavioural_paths(result.get("paths") or ())
        _nav()._need("test_layers_na" not in _nav()._test_strategy_result(state) or bool(own) or not code,
              "the run recorded no test layers (test_layers_na), but this item's paths hold code ("
              + ", ".join(code[:5]) + "): list the item's own rows in test_layers, " + _nav().layers.ROW_SHAPE)
        criteria = [row for row in result.get("criteria") or () if isinstance(row, Mapping)]
        commands = [row for row in result.get("test_commands") or () if isinstance(row, Mapping)]
        # F3: a command names a test-strategy or step-plan target it runs on; one on a target that keeps state is remote.
        named = sorted({str(row.get("target")) for row in merged_targets if isinstance(row, Mapping)})
        for row in commands:
            _nav()._need(not row.get("target") or row.get("target") in named,
                  "test command `" + str(row.get("command")) + "` names target `" + str(row.get("target")) + "`, which "
                  "is no test-strategy targets row (" + (", ".join(named) or "none recorded") + "). Name one of "
                  "those rows, or leave target out for a command that runs on the checkout. Then run the same "
                  "callback again")
        _nav().layers.check_confirms(criteria, _nav()._merge_layer_rows(run_rows, own), commands)
    except _nav().layers.LayerError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_concerns(state: Mapping[str, Any], stage: str, result: Any) -> None:
    """The concern map at the CLI gates (build plan S2.2): a done plan maps every concern for every work item, and its
    applicable messaging and observability rows point at a message table and an AD-<n> in KNOWLEDGE/architecture.md
    (``concerns.check_design``; the repository is read only when such a row applies); a done step plan maps each
    applicable concern the plan gave it to the steps that deliver it."""
    if not isinstance(result, Mapping) or result.get("outcome") != "done" or stage not in ("plan", "step-plan"):
        return
    try:
        if stage == "plan":
            _nav()._need("concerns" in result, "a done plan maps the concerns of every work item: concerns: {\"W1\": [one "
                  "row per concern: " + ", ".join(_nav().concerns.CONCERN_IDS) + "]}; a row is {id, applies: yes, decision, "
                  "anchor, owner_stage} or {id, applies: no, reason}")
            queue = result.get("work_items", state["work_items"])
            plan_concerns = _nav().concerns.canonical_plan(result["concerns"])
            _nav().concerns.check_plan(plan_concerns, [str(row.get("id")) for row in queue if isinstance(row, Mapping)])
            _nav().concerns.check_design(plan_concerns, Path(str(state.get("repo") or "")))
            return
        item = str(_nav()._current_work_item(state))
        plan_concerns = _nav()._plan_concerns(state)
        owned = _nav().concerns.owned_rows(plan_concerns, item)
        mapped = _nav().concerns.canonical_step_plan(result.get("concerns", []))
        _nav().concerns.check_step_plan(
            mapped,
            owned,
            [str(step.get("id")) for step in result.get("steps") or () if isinstance(step, Mapping)],
            item,
            deferred=(plan_concerns.get(item) == "deferred" or item not in plan_concerns),
        )
    except _nav().concerns.ConcernError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_assumptions(state: Mapping[str, Any], stage: str, result: Any) -> None:
    """Refuse a submitted done plan result without a complete assumption list, or a reflect-and-revise queue
    replacement that drops a pending work item still owning an open plan assumption.

    Runs at the CLI gates, the only route a host can submit through; the pure
    graph functions validate the field's shape when present but do not require
    it, so simulations stay independent of this rule.  Each open assumption
    must name a work item in the submitted queue.
    """
    # The open-item stages after the plan are checked by _handoff_gate, in the hand-off refusal form.
    if not isinstance(result, Mapping) or result.get("outcome") != "done":
        return
    if stage == "reflect-and-revise":
        if "work_items" not in result:
            return
        index = int(state.get("work_index", 0))
        pending_old = {
            row["id"] for row in (state.get("work_items") or ())[index + 1:]
            if isinstance(row, Mapping) and isinstance(row.get("id"), str)
        }
        if not pending_old:
            return
        new_ids = {
            row["id"] for row in (result.get("work_items") or ())
            if isinstance(row, Mapping) and isinstance(row.get("id"), str)
        }
        carried = {
            str(row.get("id")) for row in (result.get("assumptions") or ())
            if isinstance(row, Mapping) and row.get("id")
        }
        orphaned = [
            item for item in _nav().assumptions.open_items(state)
            if item.stage == "plan"
            and item.row.get("due_item") in pending_old
            and item.row.get("due_item") not in new_ids
            and str(item.row.get("id")) not in carried
        ]
        if orphaned:
            names = ", ".join(str(item.row.get("id")) + " (due_item " + str(item.row.get("due_item")) + ")"
                              for item in orphaned)
            raise _nav().NavigatorError(
                "reflect-and-revise work_items drops pending item(s) that own open plan assumption(s): "
                + names + ". Keep each target item in work_items, or carry those assumption IDs forward in "
                "this result's assumptions list."
            )
        return
    if stage != "plan":
        return
    try:
        rows = _nav().assumptions.canonical(result.get("assumptions"), stage)
        queue = result.get("work_items", state["work_items"])
        items = {row["id"] for row in queue if isinstance(row, Mapping) and "id" in row}
        _nav().assumptions.check_due_items(rows, items)
        _nav().assumptions.check_files(rows)
        _nav().assumptions.check_experiment_questions(rows, _nav().assumptions.experiment_questions(state))
    except _nav().assumptions.AssumptionError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_request(state: Mapping[str, Any], stage: str, result: Any) -> None:
    """IN1: a done intake's summary cites every request sentence S1..Sn of RUN/request.md (``shiploop_request``).  A
    content check, it runs after the shape gates (``_handoff_gate`` and those before it), so a malformed result gets
    their refusal first."""
    try:
        _nav().request_file.check(state["prompt"], stage, result)
    except _nav().request_file.RequestError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_primary(root: Path, state: Mapping[str, Any], stage: str, result: Any) -> None:
    """The primary requirements at the CLI gates (run-5 batch F6): a done spec result lists ``primary``, each ID with a
    current entry in the living spec; a done plan, or a reflect-and-revise that replaces the queue, leaves each in some work
    item's follows (F3, 2026-10-28); a done product-acceptance result's unverified rows name requirements the spec
    holds, and a primary one's lower_layer_check is a test ShipLoop's test runs passed for it (``shiploop_primary``)."""
    if stage in _nav().primary.QUEUE_STAGES and isinstance(result, Mapping) and result.get("outcome") == "done" \
            and "work_items" in result:
        _nav()._normalise_work_items(result["work_items"], allow_empty=True)   # a template follows gets its shape refusal first
    try:
        _nav().primary.check_spec(Path(str(state["repo"])), stage, result, root=root, state=state)
        _nav().primary.check_queue(state, stage, result, root=root)
        _nav().primary.check_unverified(root, state, stage, result)
    except _nav().primary.PrimaryError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_unverified(state: Mapping[str, Any], stage: str, result: Any) -> None:
    """Refuse a submitted done product-acceptance result without a usable unverified list, and a done result at a
    later stage that must restate the list (the handoff, a stage an entry is due at) but does not carry it forward.

    CLI gates only, like the assumption list: the pure graph functions check the shape when the field is
    present and do not require it, so simulations and saved runs are unaffected.
    """
    try:
        _nav().unverified.check_submitted(stage, result)
        _nav().unverified.check_restated(state, stage, result)
    except _nav().unverified.UnverifiedError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_defaults(state: Mapping[str, Any], stage: str, result: Any) -> None:
    """Refuse a submitted done spec result without a usable defaults list: a missing list, a malformed entry, a
    requirement with no current entry in the living spec (``shiploop_defaults``).  CLI gates only, like ``primary``: the
    pure graph functions check the shape when the field is present and do not require it, so simulations and saved runs
    are unaffected.  Nothing here refuses an entry for what it says."""
    try:
        _nav().defaults.check_submitted(Path(str(state["repo"])), stage, result)
    except _nav().defaults.DefaultsError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_needed_inputs(root: Path, state: Mapping[str, Any], stage: str, result: Any) -> None:
    """Refuse a submitted done discovery result without a usable, settled needed_inputs list: a missing list, a malformed
    row, a sentence the request lacks, a user_reply with no reply on record, or an input found nowhere that nothing
    settles, which is refused with the instruction to ask the user (``shiploop_needed_inputs``).  CLI gates only, like
    ``defaults``: the pure graph functions check the shape when the field is present and do not require it, so
    simulations and saved runs are unaffected."""
    try:
        _nav().needed_inputs.check_submitted(root, state, stage, result)
    except _nav().needed_inputs.NeededInputsError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


def _check_submitted_follow_on(state: Mapping[str, Any], stage: str, result: Any) -> None:
    """Refuse a submitted done handoff result without a usable follow-on list: a missing list, a malformed entry, a
    source no record of the run holds.  CLI gates only, like ``unverified``: the pure graph functions check the shape
    when the field is present and do not require it, so simulations and saved runs are unaffected.  Nothing here
    refuses an entry for what it says, so a list that recommends a follow-on run never blocks ``done``."""
    try:
        _nav().follow_on.check_submitted(state, stage, result)
    except _nav().follow_on.FollowOnError as exc:
        raise _nav().NavigatorError(str(exc)) from exc


class NextStep(NamedTuple):
    """Where a hand-off refusal's fix goes and what the model runs next (contract rule 4, X3, X4)."""
    path: Path    # the result file: <run>/inbox/<action>.md, or <action>-final-result.md on an Improve stage
    tail: str     # "then run the same callback again.", ...
    seed: bool    # an Improve stage's complete without --final-result: the fix goes into a final result to write


def _next_step(root: Path, action_id: str, command: str, final_result: Any = None) -> NextStep:
    """The ``next_step`` dispatch passes to ``_handoff_gate`` for this route."""
    if command == "complete":
        return _nav().NextStep(_nav()._result_input_path(Path(root), action_id), "then run the same callback again.", False)
    final = Path(root) / "inbox" / (action_id + "-final-result.md")
    if final_result is None:
        # Rerunning the printed complete would re-check the seed and refuse again (routes-audit M2).
        return _nav().NextStep(final, "then run the same callback again with --final-result set to that file.", True)
    path = Path(str(final_result)) if isinstance(final_result, (str, Path)) else final
    return _nav().NextStep(path, "then run the same callback again.", False)


class _Fault(NamedTuple):
    fix: str            # line 1's fix, "{result}" where the result path goes (kept short: line 1 fits 250 characters)
    seed: str           # the same fix for a final result still to be written ("adds follows")
    lines: list[str]    # line 2 (the shape, who quotes it), then the failing IDs or rows in full


def _handoff_refusal(fault: _Fault, next_step: NextStep) -> str:
    if next_step.seed:
        first = "Write a final result to " + str(next_step.path) + " that " + fault.seed + ", " + next_step.tail
    else:
        first = fault.fix.format(result=str(next_step.path)) + ", " + next_step.tail
    return "\n".join([first, *fault.lines])


def _placeholders(result: Mapping[str, Any]) -> list[str]:
    """Where a hand-off field still holds a template placeholder, as ``key[index].field`` locators."""
    found: list[str] = []

    def walk(value: Any, where: str) -> None:
        """Collect into ``found`` the location of every string value that is still a handoff placeholder."""
        if isinstance(value, str):
            if value.strip() in _nav().HANDOFF_PLACEHOLDERS:
                found.append(where)
        elif isinstance(value, Mapping):
            for key, item in value.items():
                walk(item, where + "." + str(key))
        elif isinstance(value, list):
            for index, item in enumerate(value):
                walk(item, where + "[" + str(index) + "]")

    for key in ("follows", "test_cases", "not_covered", "lessons", "knowledge", *_nav().STEP_NOTES):
        if key in result:
            walk(result[key], key)
    return found


def _handoff_fault(root: Path, state: Mapping[str, Any], stage: str, result: Mapping[str, Any],
                   command: str) -> _Fault | None:
    """The first hand-off fault of a canonical done result, or None (meaning only; the shape was checked already)."""
    repo = Path(str(state["repo"]))
    spec, architecture = repo / _nav().knowledge.HOME / "spec.md", repo / _nav().knowledge.HOME / _nav().knowledge.ARCHITECTURE
    placeholders = _nav()._placeholders(result)
    if placeholders:
        # An unfilled requirement is the one placeholder whose real value the script can list (the spec's R-<n>).
        ids = ([_nav().expectations.requirement_ids_text(repo, str(spec))]
               if any(where.endswith(".requirement") for where in placeholders) else [])
        return _nav()._Fault("Replace placeholders in {result}", "has real values",
                      ["Write the real value in place of each template placeholder (the text in angle brackets, or "
                       "R-<n>), or delete an optional field.", *ids,
                       "Still a template placeholder: " + ", ".join(placeholders) + "."])
    if stage == "step-plan":
        if "follows" not in result:
            return _nav()._Fault("Add follows to {result}", "adds follows",
                          ['Shape: "follows": ["R-3", "AD-2"]: the R-<n> this item implements and the AD-<n> it follows; '
                           "[] only when it serves none. This item's test-spec, implement, test and document "
                           "packets quote each entry."])
        known = {**_nav().knowledge.spec_entries(repo), **_nav().knowledge.entries(repo, _nav().knowledge.ARCHITECTURE)}
        absent = [ident for ident in result["follows"] if ident not in known]
        if absent:
            return _nav()._Fault("Fix the follows IDs in {result}", "fixes follows",
                          ["Cite only IDs with an entry (a line that starts with the ID) in " + str(spec) + " (R- or NFR-) or "
                           + str(architecture) + " (AD-): correct or drop any unlisted R-/NFR- (step-plan does not add "
                           "new R- entries or NFR- entries to spec.md), and drop an unlisted AD- or add its entry to " + str(architecture)
                           + ("; improve-commit that edit first." if command == "improve" else "."),
                           "No entry: " + ", ".join(absent) + "."])
        items = state.get("work_items") or ()
        idx = state.get("work_index")
        item_row = items[idx] if isinstance(idx, int) and 0 <= idx < len(items) and isinstance(items[idx], Mapping) else {}
        item_label = " ".join(
            str(part) for part in (item_row.get("title") or "", item_row.get("context") or "", result.get("summary") or "")
        )
        reimpl = (
            None
            if item_row.get("slice") == "corrective"
            else _nav().primary.reimplemented_unchanged_follows(root, state, result["follows"], item_label)
        )
        if reimpl is not None:
            case_id, req_follows, changed_reqs = reimpl
            return _nav()._Fault("Scope follows in {result} to Case " + case_id, "scopes follows to Case " + case_id,
                          ["follows cites only unchanged master requirement(s) (" + ", ".join(req_follows)
                           + ") on follow-on Case " + case_id + ", which risks reimplementing existing features.",
                           "Scope this step-plan's follows to Case " + case_id + "'s delta (" + ", ".join(changed_reqs)
                           + "), or explicitly frame this item/summary as a baseline regression/repair check."])
    if stage in _nav().assumptions.OPEN_ITEM_STAGES:
        if "assumptions" not in result:
            if stage not in _nav().assumptions.OPTIONAL_OPEN_ITEM_STAGES:
                return _nav()._Fault("Add assumptions to {result}", "adds assumptions",
                              ['Shape: the open items this stage leaves, or [] when none; each {"id", "assumption", '
                               '"disposition": "open", "settle", "reason", "due_stage", "owner" (a person, when the duty '
                               "names one)}. Later stages quote each until its due stage settles it."])
        else:
            wrong = _nav().assumptions.wrong_due_stages(result["assumptions"], stage)
            if wrong:
                return _nav()._Fault("Fix the due stages in {result}", "fixes due stages",
                              ["Name an allowed due stage (such as reflect-and-revise, from "
                               + _nav()._reflect_and_revise_producers() + ", or a later outer stage; plan/prepare at "
                               "test-strategy) as each open item's due_stage; work for a later item goes in "
                               "reflect-and-revise's work_items.",
                               "; ".join(ident + " names '" + due_stage + "'" for ident, due_stage in wrong)
                               + "; the allowed due stages are " + ", ".join(_nav().assumptions.allowed_due_stages(stage)) + "."])
            try:
                _nav().assumptions.check_files(result["assumptions"])
            except _nav().assumptions.AssumptionError as exc:
                return _nav()._Fault("Fix the evidence in {result}", "fixes evidence",
                              ["Every local evidence path an assumption cites must exist; a probed one cites its saved output.",
                               str(exc) + "."])
    if stage == _nav().item_scope.DOCUMENT_STAGE and "replan_remaining" in result and not _nav()._next_step_follows(state, stage):
        return _nav()._Fault("Remove replan_remaining or use send-back in {result}", "removes replan_remaining",
                      ["replan_remaining is only for a step before the item's last step (other steps remain to "
                       "re-sequence); at the last step report send-back or emit open items for reflect-and-revise."])
    if stage == "test-spec":
        found = _nav().expectations.check_test_cases(root, state, result)
        if found is not None:
            return _nav()._Fault(*found)
    if stage == "implement":
        missing = [key for key in _nav().STEP_NOTES if key not in result]
        if missing:
            return _nav()._Fault("Add " + " and ".join(missing) + " to {result}", "adds " + " and ".join(missing),
                          ['Shape: "learned": ["<what this step taught, for the steps after it>"], "decisions": ["<a '
                           'choice this step made and why>"], each a list of lines, ["none"] when there is nothing to '
                           "record. ShipLoop writes them into this step's commit, which the next steps' packets quote."])
        unreachable = [ident for ident in result.get("learned_from") or () if not _nav()._reachable(repo, ident)]
        if unreachable:
            return _nav()._Fault("Fix learned_from in {result}", "fixes learned_from",
                          ["Name only commits reachable from HEAD in " + str(repo) + " (the look-back lists the latest): "
                           "drop each other ID.", "Not reachable from HEAD: " + ", ".join(unreachable) + "."])
    if stage == "document" and "knowledge" not in result:
        return _nav()._Fault("Add knowledge to {result}", "adds knowledge",
                      ['Shape: {"spec": "...", "architecture": "...", "environment": "..."}: for each living file '
                       "(KNOWLEDGE/spec.md, architecture.md, environment.md), what this step changed in it or why it "
                       "needed no change. ShipLoop writes it into this step's commit."])
    if stage == "release-verify" and "lessons" not in result:
        return _nav()._Fault("Add lessons to {result}", "adds lessons",
                      ['Shape: {"learned": "...", "considerations": "...", "open_next": "..."}, each written in detail '
                       '("none" only when true). ShipLoop writes them into this run\'s release-verify knowledge commit, '
                       "which the next run's intake quotes."])
    return None


def _reflect_and_revise_producers() -> str:
    """The stages whose open item may be due at its own item's reflect-and-revise, as prose: "test-spec or document"."""
    names = list(_nav().assumptions.REFLECT_AND_REVISE_PRODUCERS)
    return (", ".join(names[:-1]) + " or " + names[-1]) if len(names) > 1 else names[0]


def _reachable(repo: Path, commit: str) -> bool:
    """Whether ``commit`` names a commit that HEAD contains (outside a checkout, as in a dry run: True, nothing to check)."""
    if not (Path(repo) / ".git").exists():
        return True
    return _nav().shiploop_git.git(Path(repo), "merge-base", "--is-ancestor", commit + "^{commit}", "HEAD").returncode == 0


def _handoff_gate(root: Path, state: Mapping[str, Any], stage: str, result: Any, command: str, *,
                  next_step: NextStep) -> None:
    """Refuse a done result whose hand-off fields its consumers cannot use (consumer contract, slice 4a).

    Runs on complete (and its check, and on an Improve stage), right after ``_knowledge_gate``, on the result those
    gates check.  It canonicalises first (X5), so a wrong type is the shape refusal ``apply`` would give, never a
    TypeError.  A refusal's line 1 is the fix, one absolute path (the result file) and ``next_step``; line 2 the shape and
    who quotes it; the failing IDs follow in full.  Checks: step-plan's follows exist as entries; test-spec's cases
    match the item's focused IDs both ways, with real criteria and requirements; release-verify has lessons; the
    open-item stages list their open items with an allowed due stage; no hand-off string is a template placeholder.
    """
    if not isinstance(result, Mapping) or result.get("outcome") != "done":
        return
    # Only the fields this gate reads: another field's shape fault stays the refusal of the gate that owns it.
    projected = {key: result[key] for key in ("outcome", "summary", *_nav().HANDOFF_FIELDS, "assumptions", "replan_remaining")
                 if key in result}
    repo = Path(str(state["repo"]))
    hint = (_nav().expectations.requirement_ids_text(repo, str(repo / _nav().knowledge.HOME / "spec.md"))
            if stage == "test-spec" and "test_cases" in projected else "")
    canonical = _nav()._canonical_result(projected, stage=stage, delivery_contract="delivery_contract_version" in state,
                                  spec_hint=hint)
    fault = _nav()._handoff_fault(Path(root), state, stage, canonical, command)
    _nav()._need(fault is None, _nav()._handoff_refusal(fault, next_step) if fault else "")


class Source(NamedTuple):
    """One value a consumer packet quotes (``handoff_sources``)."""
    key: str                 # the source kind, normally a CONSUMES key
    stage: str | None        # the producing stage; None for spec_diff (the script) and assumptions (every producer)
    action: str | None       # the producing result's action; None when nothing was recorded
    workitem: str | None     # the producing result's work item, or the consuming item for assumptions
    value: Any               # the value; None means not recorded (the renderer prints "not recorded by <stage>")
    selection: str | None = None  # consumer stage for a projected field file


class StepScope(NamedTuple):
    """What one inline implement step's hand-off quotes (``step_scope``)."""
    step: str                    # the step id
    criteria: tuple[str, ...]    # the step's criterion ids that the step plan defines, in plan order
    follows: frozenset[str]      # the follows ids kept: every AD-<n>, and each R-<n> the step's scope names
    plan_action: str             # the step plan's action (its result holds every step's criteria)


def step_scope(state: Mapping[str, Any], stage: str) -> StepScope | None:
    """The scope an implement step's hand-off is cut to, or None for the item's whole set (efficiency plan U17).

    The step quotes the criteria it lists, the test cases whose criterion is one of them, and the follows entries its
    task, those criteria and those cases name (R-<n>), with every AD-<n> kept.  None (the item set) on any other stage,
    when the step lists no criterion the plan defines or lists them all, and the follows cut alone falls back to the item's list when the scope names none of its R-<n>.  It fails
    toward more text.  Reads state only.
    """
    if stage != "implement":
        return None
    found = _nav().loops.cursor(state)
    if found is None or found[0] != "implement":
        return None
    _stage, _action_id, item = found
    step = _nav().loops.current_step(state, item)
    if not isinstance(step, Mapping):
        return None
    plan_action, plan = _nav().test_loop._step_plan(state, item)
    rows = [row for row in plan.get("criteria") or () if isinstance(row, Mapping)]
    listed = {str(ident) for ident in step.get("criteria") or ()}
    every = [str(row.get("id")) for row in rows]
    wanted = [ident for ident in every if ident in listed]
    if not plan_action or not wanted or set(wanted) == set(every):
        return None
    action = _nav().planning_revision.current_actions(state).get((item, "test-spec"))
    spec = (state.get("accepted") or {}).get(action) if action else None
    cases = [case for case in (spec.get("test_cases") or ()) if isinstance(case, Mapping)] \
        if isinstance(spec, Mapping) else []
    named = set(_SCOPE_ENTRY_ID.findall(" ".join(
        [str(step.get("task") or "")] + [str(row.get("text") or "") for row in rows if str(row.get("id")) in wanted]
        + [str(case.get("requirement") or "") for case in cases if str(case.get("criterion")) in wanted])))
    follows = [str(ident) for ident in plan.get("follows") or ()]
    kept = {ident for ident in follows if not ident.startswith(("R-", "NFR-")) or ident in named}
    if not any(ident.startswith(("R-", "NFR-")) for ident in kept):
        kept = set(follows)
    return _nav().StepScope(str(step.get("id")), tuple(wanted), frozenset(kept), str(plan_action))


def _handoff_items(state: Mapping[str, Any], stage: str) -> tuple[list[str], str | None]:
    items = [row["id"] for row in state.get("work_items") or ()
             if isinstance(row, Mapping) and isinstance(row.get("id"), str)]
    index = state.get("work_index")
    item = (items[index] if stage in _nav().stage_spec.INNER and isinstance(index, int) and 0 <= index < len(items) else None)
    return items, item


def _concern_handoff_sources(state: Mapping[str, Any], stage: str) -> list[Source]:
    """Project only the current plan's rows for work still in the queue."""
    if stage not in _nav().concerns.HANDOFF_STAGES:
        return []
    action = _nav().planning_revision.current_actions(state).get((None, "plan"))
    plan = (state.get("accepted") or {}).get(action) if action else None
    rows = plan.get("concerns") if isinstance(plan, Mapping) else None
    if not isinstance(rows, Mapping):
        return []
    items, item = _nav()._handoff_items(state, stage)
    if stage in _nav().stage_spec.INNER:
        items = [item] if item is not None else []
    return [_nav().Source("concerns", "plan", action, item_id, selected, stage)
            for item_id in items if (selected := _nav().concerns.handoff_rows(rows, item_id, stage))]


def _concern_handoff_shown(source: Source) -> fields.Shown:
    lines = ["- " + row["id"] + " (owner: " + row["owner_stage"] + "; anchor: " + row["anchor"] + "): "
             + row["decision"] for row in source.value]
    return _nav().fields.block(lines, len("\n".join(lines)), _nav().concerns.ROWS_PRINT, str(source.action),
                        str(source.selection) + "-" + str(source.workitem) + "-concerns-handoff")


def handoff_sources(root: Path, state: Mapping[str, Any], stage: str) -> list[Source]:
    """The values ``stage``'s packet quotes, in ``CONSUMES`` order (contract section 4).

    - follows: the current item's latest step plan, as ``[(id, entry_text or None), ...]`` read at render.
    - criteria, test_commands (focused rows only): the current item's latest step plan.
    - test_cases: the current item's current test-spec; at system-test-author one Source per work item.
    - not_covered: one Source per done implement result of the item after its latest step plan.
    - system_commands, lessons: the current system-test-author and release-verify results.
    - assumptions: ``assumptions.open_items``: at step-plan the plan's rows naming the item; at reflect-and-revise,
      product-acceptance and handoff every open row; at another stage the rows naming that stage as due stage.
    - spec_diff: ``knowledge_home.spec_diff`` (None without a run baseline or outside a checkout).
    Applicable plan concerns follow the fixed CONSUMES fields when the stage owns them or acceptance needs them.
    At an inline implement step, follows, criteria and test_cases are cut to ``step_scope`` when it is not None.
    A key with nothing recorded is a Source whose value is None. Reads state and files; spec_diff uses Git diffs.
    An unknown stage raises ValueError.
    """
    if stage not in _nav().CONSUMES:
        raise ValueError("unknown stage for CONSUMES: " + repr(stage))
    current = _nav().planning_revision.current_actions(state)
    accepted = state.get("accepted") or {}
    items, item = _nav()._handoff_items(state, stage)
    repo = Path(str(state["repo"]))
    scope = _nav().step_scope(state, stage)
    sources: list[Source] = []
    for key in _nav().CONSUMES[stage]:
        if key == "spec_diff":
            sources.append(_nav().Source(key, None, None, None, _nav().knowledge.spec_diff(Path(root), state)))
        elif key == "assumptions":
            rows = _nav().assumptions.open_items(state)
            if stage == "step-plan":
                rows = [found for found in rows if found.stage == "plan" and found.row.get("due_item") == item]
            elif stage not in _nav()._EVERY_OPEN_ITEM:
                rows = [found for found in rows if found.row.get("due_stage") == stage]
            sources.append(_nav().Source(key, None, None, item, rows))
        elif key in ("follows", "criteria", "test_commands"):
            action, plan = _nav().test_loop._step_plan(state, item) if item else (None, {})
            value = plan.get(key) if action else None
            if key == "follows" and value is not None:
                value = [(ident, _nav().knowledge.entry_text(repo, ident)) for ident in value]
            if key == "test_commands" and value is not None:
                value = [row for row in value if isinstance(row, Mapping) and row.get("suite") == "focused"]
            if scope is not None and value is not None and key == "follows":
                value = [pair for pair in value if str(pair[0]) in scope.follows]
            if scope is not None and value is not None and key == "criteria":
                value = [row for row in value if isinstance(row, Mapping) and str(row.get("id")) in scope.criteria]
            sources.append(_nav().Source(key, "step-plan", action, item, value))
        elif key == "test_cases":
            for owner in (items if stage == "system-test-author" else [item]):
                action = current.get((owner, "test-spec")) if owner else None
                found = accepted.get(action) if action else None
                value = found.get(key) if isinstance(found, Mapping) else None
                if scope is not None and isinstance(value, list):
                    value = [case for case in value if isinstance(case, Mapping)
                             and str(case.get("criterion")) in scope.criteria]
                number = _nav().test_loop.step_number(state, str(owner)) if stage in ("test", "document") and owner else None
                if number is not None and isinstance(value, list):
                    # A step's test stage builds out the cases due by its step, and its document stage (whose review
                    # judges the step) reads the same ones (design T §8): earlier steps' cases still run.
                    due = set(_nav().iteration.due_cases(value, _nav().test_loop._plan_steps(_nav().test_loop._step_plan(state, str(owner))[1]),
                                                  number))
                    value = [case for case in value if isinstance(case, Mapping) and str(case.get("id")) in due]
                sources.append(_nav().Source(key, "test-spec", action, owner, value))
        elif key == "not_covered":
            plan_action, _plan = _nav().test_loop._step_plan(state, item) if item else (None, {})
            done = _nav().planning_revision.step_actions(state, item, "implement") if plan_action else []
            for action in done or [None]:
                found = accepted.get(action) if action else None
                sources.append(_nav().Source(key, "implement", action, item,
                                      found.get(key) if isinstance(found, Mapping) else None))
        else:
            producer = {"system_commands": "system-test-author", "lessons": "release-verify"}[key]
            action = current.get((None, producer))
            found = accepted.get(action) if action else None
            sources.append(_nav().Source(key, producer, action, None, found.get(key) if isinstance(found, Mapping) else None))
    return sources + _nav()._concern_handoff_sources(state, stage)
