"""HTML and Markdown report rendering for ShipLoop handoffs and milestones."""

from __future__ import annotations

from collections.abc import Mapping
import html
from pathlib import Path
from typing import Any


_NAV = None


def _nav():
    if _NAV is not None:
        return _NAV
    import shiploop_navigator as nav
    return nav


def _leftovers(root: Path | None, state: Mapping[str, Any]) -> dict[str, Any] | None:
    """What the run left in the source repository (read live; display only)."""
    if state["execution_mode"] != "navigator-worktree" or root is None:
        return None
    try:
        import shiploop_workspace as workspace
    except ImportError:  # pragma: no cover - supports package-style local imports.
        from . import shiploop_workspace as workspace  # type: ignore
    found = workspace.leftovers(Path(root).parent)
    return found if found and found["items"] else None


def _leftovers_section(found: dict[str, Any] | None) -> list[str]:
    if found is None:
        return []
    rows = []
    for item in found["items"]:
        commands = "\n".join(item["commands"])
        rows.append("<tr>"
                    f"<td>{html.escape(item['kind'])}</td>"
                    f"<td>{html.escape(item['branch'])}</td>"
                    f"<td>{html.escape(item['note'])}</td>"
                    f"<td><pre>{html.escape(commands)}</pre></td>"
                    "</tr>")
    return [
        "<h2>Left in your repository</h2>",
        "<p>ShipLoop does not delete branches or worktrees itself. This run left these in "
        + html.escape(found["source"]) + ". <code>git branch -d</code> refuses to delete unmerged work; "
        "the kept attempts are the only ones that need <code>-D</code>.</p>",
        "<table><thead><tr><th>What</th><th>Branch</th><th>Note</th><th>To remove it</th></tr></thead><tbody>",
        *rows,
        "</tbody></table>",
    ]


def _e(value: Any) -> str:
    return html.escape(str(value))


def _cells(values: Any) -> str:
    return "<tr>" + "".join("<td>" + _nav()._e(value) + "</td>" for value in values) + "</tr>"


def _table(heads: tuple[str, ...], rows: list[str]) -> list[str]:
    return ["<table><thead><tr>" + "".join("<th>" + _nav()._e(head) + "</th>" for head in heads) + "</tr></thead><tbody>",
            *rows, "</tbody></table>"]


def _spec_diff_section(state: Mapping[str, Any], root: Path | None) -> list[str]:
    if root is None:
        return []
    found = _nav().knowledge.spec_diff(root, state)
    try:
        baseline = (Path(root) / _nav().knowledge.RUN_BASELINE).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        baseline = ""
    baseline = baseline[:12]
    if (Path(root) / _nav().knowledge.RUN_STARTING_KNOWLEDGE).exists():
        baseline = "starting bytes; HEAD " + baseline
    lines = ["<h2>Spec and architecture changes</h2>"]
    if found is None:
        lines.append("<p>not computed: " + _nav()._e(state["repo"]) + " is not a Git checkout, or baseline/diff evidence is unavailable.</p>")
    elif not found:
        lines.append("<p>none since the run began (baseline " + _nav()._e(baseline) + ").</p>")
    else:
        lines += ["<p>The uncut diff of docs/shiploop/spec.md and architecture.md since the run began (baseline "
                  + _nav()._e(baseline) + "):</p>", "<pre>" + _nav()._e(found) + "</pre>"]
    return lines


def _item_handoff_lines(state: Mapping[str, Any], current: Mapping[Any, str], item: Mapping[str, Any]) -> list[str]:
    """One work item's hand-offs; [] when its step plan never ran."""
    ident = str(item.get("id"))
    plan_action, plan = _nav().test_loop._step_plan(state, ident)
    if not plan_action:
        return []
    accepted = state["accepted"]
    follows = plan.get("follows")
    lines = ["<h3>" + _nav()._e(ident + " " + str(item.get("title") or "")) + "</h3>",
             "<p>Follows: " + (_nav()._NOT_RECORDED if follows is None else _nav()._e(", ".join(follows) or "none")) + "</p>"]
    spec_action = current.get((ident, "test-spec"))
    if spec_action:
        cases = accepted[spec_action].get("test_cases")
        if cases is None:
            lines.append("<p>Test cases: " + _nav()._NOT_RECORDED + "</p>")
        elif not cases:
            lines.append("<p>Test cases: none</p>")
        else:
            lines += _nav()._table(("ID", "Criterion", "Requirement", "Oracle", "Red", "Green"),
                            [_nav()._cells(case.get(key, "") for key in ("id", "criterion", "requirement", "oracle", "red",
                                                                    "green")) for case in cases])
    for label, action in _nav()._item_actions(state, ident, "implement", current):
        rows = accepted[action].get("not_covered")
        if rows is None:
            text = _nav()._NOT_RECORDED
        elif not rows:
            text = "none"
        else:
            text = "; ".join(str(row.get("behaviour", "")) + " (" + str(row.get("reason", "")) + ")" for row in rows)
        lines.append("<p>Not covered by a test case (" + _nav()._e(label) + "): " + _nav()._e(text) + "</p>")
    return lines


def _lessons_message(state: Mapping[str, Any], lessons: Mapping[str, Any]) -> str:
    """The release-verify lessons commit's exact message: the commit's own when the checkout has it, else rebuilt."""
    subject = _nav().knowledge.knowledge_subject(state, "release-verify")
    found = _nav().knowledge.last_lessons(Path(str(state["repo"])))
    if found is not None and found.subject == subject:
        return found.subject + ("\n\n" + found.body if found.body else "")
    return subject + "\n\n" + _nav().knowledge.lessons_body(lessons, _nav()._lessons_open_items(state))


def _working_tree_branch(state: Mapping[str, Any], root: Path | None) -> str | None:
    """The source branch when this isolated run's newest return was a working-tree return, else None."""
    if root is None or state.get("execution_mode") != "navigator-worktree":
        return None
    try:
        import shiploop_workspace as workspace
    except ImportError:  # pragma: no cover - supports package-style local imports.
        from . import shiploop_workspace as workspace  # type: ignore
    if workspace.return_kind(Path(root).parent) != "working-tree-return":
        return None
    try:
        return str(_nav().store.read_record(Path(root).parent / "workspace.md").get("source_branch") or "your branch")
    except (OSError, ValueError):
        return "your branch"


def _handoff_sections(state: Mapping[str, Any], root: Path | None) -> list[str]:
    """The report's record of what each stage handed to the next (consumer contract 6.1), every value escaped.

    A section whose producing stage never ran is omitted; one whose stage ran without the field says "not recorded",
    which is not the same as none (the ``unverified.html_section`` convention).
    """
    current = _nav().planning_revision.current_actions(state)
    accepted = state["accepted"]
    lines = _nav()._spec_diff_section(state, root)
    items = [line for item in state.get("work_items") or () for line in _nav()._item_handoff_lines(state, current, item)]
    if items:
        lines += ["<h2>Work item hand-offs</h2>", *items]
    if any(stage in _nav().assumptions.STAGES for _item, stage in current):
        still = _nav().assumptions.open_items(state)
        lines.append("<h2>Open items</h2>")
        if not still:
            lines.append("<p>None open.</p>")
        else:
            lines += _nav()._table(("Recorded by", "ID", "Assumption", "Settle", "Reason", "Due", "Owner"), [
                _nav()._cells((found.stage + (" " + str(found.workitem) if found.workitem else ""),
                        *(found.row.get(key, "") for key in ("id", "assumption", "settle", "reason")),
                        _nav().assumptions.due(found.row), found.row.get("owner", "")))
                for found in still])
    system_action = current.get((None, _nav().RECORDED_COMMANDS["system_commands"]))
    if system_action:
        rows = accepted[system_action].get("system_commands")
        lines.append("<h2>System tests</h2>")
        if rows is None:
            lines.append("<p>System tests: " + _nav()._NOT_RECORDED + "</p>")
        elif not rows:
            lines.append("<p>System tests: none</p>")
        else:
            lines += _nav()._table(("Command", "Suite", "IDs"), [_nav()._cells((row.get("command", ""), row.get("suite", ""),
                                                                   ", ".join(row.get("ids") or ()))) for row in rows])
    verify_action = current.get((None, "release-verify"))
    if verify_action:
        lessons = accepted[verify_action].get("lessons")
        lines.append("<h2>Lessons</h2>")
        if lessons is None:
            lines.append("<p>Lessons: " + _nav()._NOT_RECORDED + "</p>")
        else:
            message = _nav()._lessons_message(state, lessons)
            branch = _nav()._working_tree_branch(state, root)
            if branch is not None:
                lines.append("<p>" + _nav()._e("This run's commits did not reach " + branch + " (working-tree return). Commit "
                                        "the returned files, or make an empty commit when there are none, with exactly "
                                        "this message, so the next run's intake quotes the lessons:") + "</p>")
            else:
                lines.append("<p>The release-verify knowledge commit's message, which the next run's intake quotes:</p>")
            lines.append("<pre>" + _nav()._e(message) + "</pre>")
    return lines


def _render_report(state: Mapping[str, Any], root: Path | None = None) -> str:
    """Derive a small escaped report with a live worktree-return projection."""
    _nav().validate(state)
    outcome = "complete" if state["status"] == "done" else "unfinished"
    title = "ShipLoop navigator report"
    rows = []
    for entry in state["history"]:
        workitem = entry["workitem"] or "—"
        refs = state["accepted"][entry["action"]].get("evidence_refs", [])
        reference_text = ", ".join(str(value) for value in refs) if refs else "—"
        rows.append(
            "<tr>"
            f"<td>{html.escape(entry['stage'])}</td>"
            f"<td>{html.escape(entry['outcome'])}</td>"
            f"<td>{html.escape(workitem)}</td>"
            f"<td>{html.escape(entry['summary'])}</td>"
            f"<td>{html.escape(reference_text)}</td>"
            "</tr>"
        )
    reason = state.get("status_reason")
    status_note = (
        "Agent-declared completion; this report does not independently prove checks, repository state, artifacts, deployment, or external effects."
        if outcome == "complete"
        else "Unfinished navigator state."
    )
    reason_html = (
        "" if reason is None else f"<p>Reason: {html.escape(str(reason))}</p>"
    )
    plan_obs = _nav().planning_status.plan_observability(root, state)
    plan_slice_by_id = {row["id"]: row for row in plan_obs.get("work_items") or ()}
    progress: list[str] = []
    for index, item in enumerate(state["work_items"]):
        if index < state["work_index"]:
            progress_label = "done"
        elif state["stage"] == "inner-loop" and index == state["work_index"]:
            progress_label = (
                state["status"]
                + ": "
                + state["inner_loops"][item["id"]]["stage"]
            )
        else:
            progress_label = "pending"
        meta_row = plan_slice_by_id.get(item["id"], {})
        slice_tag = meta_row.get("slice") or ""
        concerns_tag = meta_row.get("concerns_mode") or ""
        extra = [part for part in (slice_tag, "concerns " + concerns_tag if concerns_tag == "deferred" else "") if part]
        suffix = f" ({', '.join(extra)})" if extra else ""
        progress.append(
            "<tr>"
            f"<td>{html.escape(item['id'])}</td>"
            f"<td>{html.escape(item['title'] + suffix)}</td>"
            f"<td>{html.escape(progress_label)}</td>"
            "</tr>"
        )
    progress_section = (
        []
        if not progress
        else [
            "<h2>Work item progress</h2>",
            "<table><thead><tr><th>Work item</th><th>Title</th><th>Progress</th></tr></thead><tbody>",
            *progress,
            "</tbody></table>",
        ]
    )
    planning_section: list[str] = []
    loop_info = plan_obs.get("loop") if isinstance(plan_obs.get("loop"), Mapping) else None
    probed_rows = plan_obs.get("probed_rows") or ()
    exp_qs = plan_obs.get("experiment_questions") or ()
    exp_dirs = plan_obs.get("experiments") or ()
    snaps = plan_obs.get("snapshots") or ()
    has_slice_or_defer = any(row.get("slice") or row.get("concerns_mode") == "deferred"
                             for row in plan_obs.get("work_items") or ())
    if probed_rows or exp_qs or exp_dirs or snaps or has_slice_or_defer or (
            isinstance(loop_info, Mapping) and int(loop_info.get("action_number") or 1) > 1):
        iters = loop_info.get("action_number", 1) if isinstance(loop_info, Mapping) else 1
        planning_section.append("<h2>Planning experiments &amp; slicing</h2>")
        planning_section.append(
            "<p>"
            + html.escape(f"Plan Until Loop iterations: {iters}; sandboxes: {len(exp_dirs)}; "
                          f"draft snapshots: {len(snaps)}; probed assumptions: {len(probed_rows)}.")
            + "</p>"
        )
        if exp_qs:
            q_rows = "".join(
                "<tr>"
                f"<td>{html.escape(str(q.get('id') or ''))}</td>"
                f"<td>{html.escape(str(q.get('status') or ''))}</td>"
                f"<td>{html.escape(str(q.get('assumption_id') or '—'))}</td>"
                f"<td>{html.escape(str(q.get('effect') or q.get('question') or ''))}</td>"
                "</tr>"
                for q in exp_qs
            )
            planning_section.append(
                "<table><thead><tr><th>Question</th><th>Status</th><th>Assumption</th><th>Effect / Prompt</th></tr></thead><tbody>"
                + q_rows + "</tbody></table>"
            )
        if probed_rows:
            p_rows = "".join(
                "<tr>"
                f"<td>{html.escape(str(row.get('id') or ''))}</td>"
                f"<td>{html.escape(str(row.get('question') or '—'))}</td>"
                f"<td>{html.escape(str(row.get('check') or ''))}</td>"
                f"<td>{html.escape(str(row.get('effect') or row.get('statement') or ''))}</td>"
                "</tr>"
                for row in probed_rows
            )
            planning_section.append(
                "<table><thead><tr><th>Assumption</th><th>Question</th><th>Check</th><th>Effect / Decision</th></tr></thead><tbody>"
                + p_rows + "</tbody></table>"
            )
    testing_obs = _nav().testing_status.testing_observability(root, state)
    testing_section: list[str] = []
    if testing_obs.get("has_evidence"):
        testing_section.append("<h2>Testing evidence &amp; fix-forward</h2>")
        f_list = testing_obs.get("findings") or ()
        r_list = testing_obs.get("replans") or ()
        m_list = testing_obs.get("not_exercisable_mutants") or ()
        testing_section.append(
            "<p>"
            + html.escape(
                f"Findings: {len(f_list)} ({int(testing_obs.get('findings_settled') or 0)} settled); "
                f"fix-forward replans: {len(r_list)}; "
                f"auto-registered sub-cases: {int(testing_obs.get('auto_subcases_count') or 0)}; "
                f"not-exercisable mutants: {len(m_list)}; "
                f"test Proof re-checks: {int(testing_obs.get('test_proof_rechecks') or 0)}."
            )
            + "</p>"
        )
        if f_list:
            f_rows = "".join(
                "<tr>"
                f"<td>{html.escape(str(row.get('id') or ''))}</td>"
                f"<td>{html.escape(str(row.get('impact') or ''))}</td>"
                f"<td>{html.escape('settled' if row.get('settled') else 'open')}</td>"
                f"<td>{html.escape(str(row.get('finding') or ''))}</td>"
                "</tr>"
                for row in f_list
            )
            testing_section.append(
                "<table><thead><tr><th>Finding</th><th>Impact</th><th>Status</th><th>Detail</th></tr></thead><tbody>"
                + f_rows + "</tbody></table>"
            )
    workspace_return = _nav()._workspace_return_projection(root, state)
    workspace_section: list[str] = []
    if workspace_return is not None:
        if workspace_return["verified"] == "true":
            current = (
                "currently verified (status: " + workspace_return["status"]
                + "; kind: " + workspace_return["kind"] + ")."
            )
        else:
            current = workspace_return["status"] + "."
        workspace_section = [
            "<h2>Workspace return</h2>",
            "<p>Return receipt: " + html.escape(workspace_return["receipt"]) + "</p>",
            "<p>Current workspace return: " + html.escape(current) + "</p>",
            "<p>Historical host reports in accepted transitions do not establish current "
            "workspace return status.</p>",
        ]
    delivery_section = _nav().consumer_delivery.html_section(state)
    leftover_section = _nav()._leftovers_section(_nav()._leftovers(root, state))
    report_tail = ["</tbody></table>", *progress_section, *planning_section, *testing_section, *_nav()._handoff_sections(state, root), *_nav().unverified.html_section(state),
                   *_nav().follow_on.html_section(state, root), *workspace_section,
                   *leftover_section, delivery_section, "</body></html>"]
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en"><head><meta charset="utf-8">',
            f"<title>{html.escape(title)}</title></head><body>",
            f"<h1>{html.escape(title)}</h1>",
            f"<p>Outcome: {html.escape(outcome)}</p>",
            f"<p>{html.escape(status_note)}</p>",
            "<h2>Progress snapshot</h2>",
            "<pre>" + html.escape("\n".join(_nav()._progress_lines(state))) + "</pre>",
            reason_html,
            "<h2>Original request</h2>",
            f"<pre>{html.escape(state['prompt'])}</pre>",
            *_nav().defaults.html_section(state),
            *_nav().defaults.revisions_section(state),
            *_nav().owner_notes.html_section(root, state),
            "<h2>Accepted transitions</h2>",
            "<table><thead><tr><th>Stage</th><th>Outcome</th><th>Work item</th><th>Summary</th><th>Evidence references</th></tr></thead><tbody>",
            *rows,
            *report_tail,
        ]
    ) + "\n"
