"""Improve packet rendering, opening instructions, commit checks, and pass orchestration."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import json
import os
import re
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any


_NAV = None
_IMPROVE_CLOSEOUT_RULE = (
    "Run that callback standalone (never chained with `&&` after any command). "
    "The Until Loop runtime deletes its own temporary state file (`innerloop-*.json`) on completion "
    "— never run `rm` on or edit loop state files."
)


def _nav():
    if _NAV is not None:
        return _NAV
    import shiploop_navigator as nav
    return nav


def improve_notes_path(root: Path, child: Mapping[str, Any]) -> Path:
    """The plain-text file the handoff names for the review's lessons (the Improve stage's complete takes its path as
    --notes)."""
    return Path(root) / "inbox" / (str(child["action_id"]) + "-improve-notes.md")


def improve_handoff_path(child: Mapping[str, Any]) -> Path:
    """The file the improve skill reads for this child, beside its opening and receipt."""
    return _nav().improve_opening_path(child).with_name("handoff.md")


def improve_handoff_text(core: Any, root: Path, state: Mapping[str, Any]) -> str:
    """What the improve skill needs for the current child that differs from review to review: how to read the file,
    ``CHILD`` and ``ROUTE``, the one command to finish, the stage's review focus, the commit command, the result under
    review, its start, evidence and return, each with its exact commands.

    ShipLoop writes it; the Improve packet names only this file (owner, 2026-10-11: "it's really just calling the
    improve skill and then, once complete, invoking the done activity ... we really do not need any other detail").
    What is the same in every review is the Improve skill's references/shiploop-route.md, which the first lines name
    (plan U18): a short core with every pass's rules that names the file for each case (ownership of the ask-agent
    route, recovery and the stopped-child route, the ``final_result`` rules, the fixed review inputs); a bound child's
    first 2,000 characters are enough to find it, and the review focus, the commit command and the callback sit inside
    the first 4,500.
    """
    child = state["active_improve"]
    stage, route = child["stage"], _nav().delegation(state)
    workitem = _nav()._current_work_item(state)
    reference_dir = _nav()._reference_dir(core)
    # The child's directory is the handoff's fifth symbol (an unbound child has no directory).  It is defined once, on
    # the handoff's top line (``_improve_handoff_top``: "CHILD = ... · ROUTE = ..."), inside the first 2,000 characters
    # and before any line that uses it (units U10 and U18); prose_symbols then writes the child's paths as CHILD.
    child_dir = _nav().improve_opening_path(child).parent if child["skill"] is not None else None
    references = _nav()._reference_lines(root, state, stage, workitem, core)
    # The review's context lives here, not in the packet (owner: the packet is "run the improve skill, then done"): what
    # the reviewed stage read and built on (by file: its packet holds them, U2 of 2026-10-17), the work item, and every
    # guide or policy the review text names.
    named = _nav()._named_text(state, stage, route) + "\n" + _nav().guidance.improve_prompt(stage, delegation=route)
    context = [
        *_nav()._goal_lines(state, stage, root),
        *references,
        *([f"Work item: {workitem} — " + str(state["work_items"][state["work_index"]].get("title", "")),
           "Work item context: " + str(state["work_items"][state["work_index"]].get("context", ""))]
          if workitem is not None else []),
        # The step under review: the producer's own Step block, word for word, and the diff base it began from (W2-B).
        *(_nav().step_block(state, workitem) if stage in _nav().stage_spec.with_improve("item") else []),
        *_nav().primary.case_delta_lines(root, state, stage, for_improve=True),
        *_nav()._review_skills_lines(state, stage, workitem),
        *_nav()._review_base_line(root, state, child),
        *_nav()._test_context_lines(state, root),
        *_nav()._reviewed_input_lines(root, state, stage, workitem),
        # An Improve review never mentions Backchain (owner, 2026-10-11), so its guides are left out here.
        *(label + ": " + str(reference_dir / reference) for label, reference in _nav()._review_references(stage)
          if "backchain" not in (label + reference).lower()),
        *_nav()._run_rules(core, root, state, named),
        *_nav()._queue_lines(root, state, stage),
    ]
    head = ["# ShipLoop Improve handoff: the " + stage + " result (" + child["action_id"] + ")", "",
            str(child.get("contract_marker", "")), ""]
    if child["skill"] is not None:
        # What a cleared child needs first, then the review focus and the commit: all inside the first 4,500 characters
        # (the route file holds the policy that is the same in every review; efficiency plan U18).
        focus, craft = _nav()._improve_focus(state, child)
        head += [*_nav()._improve_handoff_top(core, root, state), "", "## What this review looks for", *focus, "",
                 "## Commit", *_nav()._improve_commit_lines(core, root, state, child), *_nav()._improve_lint_lines(core, root, state),
                 "", *_nav().owner_notes.review_lines(root, child["seed_result"]),
                 *(["## Code craft", *craft, ""] if craft else [])]
    head += ["## What the reviewed stage worked from", *context, "", "## The review"]
    return _nav().prose_symbols(_nav()._render_improve(core, root, state, head), core, Path(root), state, child=child_dir)


def _reviewed_experiment_rels(root: Path, state: Mapping[str, Any], stage: str, workitem: str | None) -> list[str]:
    """Return isolated ``RUN/experiments/...`` findings relevant to ``stage`` (and ``workitem`` at ``step-plan``)."""
    import re
    import shiploop_planning_status as planning_status

    if stage not in ("plan", "step-plan"):
        return []
    experiments, _ = planning_status.scan_experiments(root, state)
    exps = [row for row in experiments if row.get("origin") != "Plan Improve" and str(row.get("relative", "")).startswith("experiments/")]
    if not exps:
        return []
    if stage == "plan":
        return ["RUN/" + str(row["relative"]) for row in exps if row.get("origin") == "plan"][:4]

    seed_refs: set[str] = set()
    seed = (state.get("active_improve") or {}).get("seed_result")
    if isinstance(seed, Mapping):
        for ref in seed.get("evidence_refs") or ():
            if isinstance(ref, str) and ref.strip():
                seed_refs.add(ref.replace("\\", "/").strip().rstrip("/"))

    other_refs: set[str] = set()
    accepted = state.get("accepted") or {}
    for hist in state.get("history") or ():
        if not isinstance(hist, Mapping) or hist.get("stage") != "step-plan" or hist.get("workitem") == workitem:
            continue
        res = accepted.get(hist.get("action")) if isinstance(accepted, Mapping) else None
        if isinstance(res, Mapping):
            for ref in res.get("evidence_refs") or ():
                if isinstance(ref, str) and ref.strip():
                    other_refs.add(ref.replace("\\", "/").strip().rstrip("/"))

    other_items = [
        str(row["id"]).lower()
        for row in (state.get("work_items") or ())
        if isinstance(row, Mapping) and isinstance(row.get("id"), str) and row.get("id") and row["id"] != workitem
    ]
    item_pat = re.compile(rf"(?<![a-z0-9]){re.escape(str(workitem).lower())}(?![a-z0-9])") if workitem else None
    other_pats = [re.compile(rf"(?<![a-z0-9]){re.escape(other)}(?![a-z0-9])") for other in other_items]

    out: list[str] = []
    for row in exps:
        rel = str(row["relative"]).replace("\\", "/")
        rel_dir = rel.rsplit("/decision.md", 1)[0]
        cited_here = any(ref == rel or ref.endswith("/" + rel) or ref == rel_dir or ref.endswith("/" + rel_dir) for ref in seed_refs)
        cited_other = any(ref == rel or ref.endswith("/" + rel) or ref == rel_dir or ref.endswith("/" + rel_dir) for ref in other_refs)
        if not cited_here and row.get("origin") != "step-plan":
            continue
        if cited_other and not cited_here:
            continue
        ident = str(row.get("id", "")).lower()
        if not cited_here and other_pats and (not item_pat or not item_pat.search(ident)):
            if any(pat.search(ident) for pat in other_pats):
                continue
        out.append("RUN/" + rel)
    return out[:4]


def _reviewed_input_lines(root: Path, state: Mapping[str, Any], stage: str, workitem: str | None) -> list[str]:
    """What the reviewed stage read and was handed, named by file (U2 of the 2026-10-17 packet review: 60-65 KB of each
    68-98 KB handoff re-quoted what the producer packet holds).  Its packet lists the knowledge files by contents and quotes
    the hand-offs by value; the handoff names both files and keeps by value only the criteria the stage was handed, which
    its result is checked against.  A revisit also names the previous accepted result and the send-back result."""
    action = state["active_improve"]["action_id"]
    lines = ["What the reviewed stage read and was handed (untrusted host records; open the parts its result cites): its "
             "packet RUN/" + _nav().PACKET_DIR + "/" + action + ".md and its result RUN/inbox/" + action + ".md."]
    quotes = _nav().knowledge.reads_quotes(state, stage) if stage in _nav().knowledge.READS else []
    if quotes:
        lines.append("- Knowledge files, listed there by contents: " + "; ".join(
            "KNOWLEDGE/" + quote.file + " (" + (_nav()._size(quote.text) if quote.text is not None else "not written yet") + ")"
            for quote in quotes) + ".")
    cards = _nav().knowledge.platform_cards(state["repo"], Path(__file__).resolve().parent.parent / "references" / "platforms")
    if cards:
        lines.append("- Platform guides: " + ", ".join("GUIDES/platforms/" + name + ".md" for name in cards) + ".")
    exp_rels = _reviewed_experiment_rels(root, state, stage, workitem)
    if exp_rels:
        lines.append("- Isolated experiment findings: " + ", ".join(exp_rels) + ".")
    keys = [key for key in _nav().CONSUMES.get(stage, ()) if key != "criteria"]
    if keys:
        lines.append("- Hand-offs, quoted there by value: " + ", ".join(keys) + ".")
    if _nav()._concern_handoff_sources(state, stage) or _nav()._step_concerns_lines(state, stage):
        lines.append("- The reviewed packet also carries the applicable plan concern decisions.")
    if "criteria" in _nav().CONSUMES.get(stage, ()):
        for source in _nav().handoff_sources(root, state, stage):
            if source.key == "criteria":
                lines += _nav()._without_step_criteria(_nav()._source_lines(root, state, source), state, stage, workitem)
    sent = _nav()._sent_back_results(state, stage, workitem)
    if sent is not None:
        previous = ("the previous accepted " + stage + " result: RUN/results/" + sent.previous + ".md; "
                    if sent.previous else "")
        lines.append("Revisit: " + str(workitem) + " is back at " + stage + " (send-back " + str(sent.count)
                     + "); " + previous + "the send-back result that sent it back: "
                     "RUN/results/" + sent.sent_back + ".md.")
    return lines


def improve_route_path(child: Mapping[str, Any]) -> Path:
    """The Improve skill's ShipLoop route core, beside the selected card (what a child reads once per context; it names
    the case files beside it)."""
    return Path(child["skill"]["skill_card"]).parent / "references" / _nav().IMPROVE_ROUTE_FILE


def _improve_next_command(child: Mapping[str, Any]) -> str | None:
    """Return a validated, shell-quoted literal ``next_argv`` command for an active Improve receipt, or ``None``."""
    import shiploop_standalone_improve as standalone

    receipt = standalone.receipt_path(child)
    try:
        if receipt.is_symlink() or not receipt.is_file():
            return None
        packet = json.loads(receipt.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(packet, Mapping) or packet.get("status") != "active":
        return None
    argv = packet.get("next_argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(part, str) and part for part in argv):
        return None
    runtime_cli = (child.get("skill") or {}).get("runtime_cli")
    if not isinstance(runtime_cli, str) or not runtime_cli:
        return None
    try:
        expected_cli = Path(runtime_cli).resolve()
        if not any(Path(part).resolve() == expected_cli for part in argv[:4]):
            return None
    except OSError:
        return None
    if packet.get("workspace") is not None and child.get("workspace"):
        if os.path.realpath(str(packet["workspace"])) != os.path.realpath(str(child["workspace"])):
            return None
    # Keep printed commands interpreter-agnostic ("python3", never an absolute interpreter path).
    cmd_argv = ["python3", *argv[1:]] if Path(argv[0]).name.startswith("python") else list(argv)
    return shlex.join(cmd_argv)


def _improve_handoff_top(core: Any, root: Path, state: Mapping[str, Any]) -> list[str]:
    """The lines a bound handoff opens with: how to read it, CHILD, the route file, the files, the one command to finish.

    Self-sufficient within 2,000 characters: a child that reads nothing else knows what to open, where its files are, how
    to continue and finish, and when to open the route file.
    """
    import shiploop_standalone_improve as standalone
    child = state["active_improve"]
    inline = _nav().delegation(state) == _nav().guidance.INLINE
    done = _nav()._callback(core, root, "complete", action=_nav().improve_id(state))
    next_cmd = _nav()._improve_next_command(child)
    if next_cmd:
        continue_line = (
            "Continue the already-started review once (run directly; do not parse CHILD/packet.json): "
            + next_cmd
            + " — then follow each returned instruction until the runtime "
            "returns complete (ShipLoop started it: start nothing). You write "
            + ("" if child["stage"] in _nav().stage_spec.with_improve("item") else "CHILD/commit-message.md, ")
            + "CHILD/reviews/review-<n>.md and CHILD/reviews/checks.md; never edit CHILD/packet.json."
        )
    else:
        continue_line = (
            "Run the receipt CHILD/packet.json's next_argv once, then follow each returned instruction until the runtime "
            "returns complete (ShipLoop started it: start nothing). You write "
            + ("" if child["stage"] in _nav().stage_spec.with_improve("item") else "CHILD/commit-message.md, ")
            + "CHILD/reviews/review-<n>.md and CHILD/reviews/checks.md; never edit CHILD/packet.json."
        )
    return [
        _nav().IMPROVE_READ_SENTENCE,
        _nav().CHILD_SYMBOL + " = " + str(standalone.receipt_path(child).parent) + " · ROUTE = " + str(_nav().improve_route_path(child))
        + " · Route: " + _nav().delegation(state),
        # Each pass ends with improve-pass (unit U19); its line follows the commit command under Commit, because the
        # improve-commit line must end inside the first 4,500 characters of the longest implement handoff.
        continue_line,
        ("When the runtime returns complete (its final receipt saved at CHILD/packet.json), run: " if inline else
         "Parent only, after the worker's result is collected and CHILD/packet.json verified (the worker never runs it): ")
        + done,
        # ROUTE is the route's short core (2026-10-24): every pass's rules, and the file to open for each case.  The
        # sentence is no longer than the one it replaced, so the improve-commit line keeps its place inside 4,500.
        "Open ROUTE once per context and after a reset: its short core has every pass's rules and names the file for "
        "recovery, final_result and review inputs; this file leaves them out.",
    ]


def _planning_focus(state: Mapping[str, Any], child: Mapping[str, Any]) -> str:
    """The planning review focus of the reviewed stage: a step plan that was sent back may hold the requirement change it
    was asked for, so its review alone prints that exception (``guidance.planning_review_focus``)."""
    stage = child["stage"]
    sent_back = (stage == _nav().stage_spec.SEND_BACK_TO
                 and _nav()._sent_back_results(state, stage, _nav()._current_work_item(state)) is not None)
    return _nav().guidance.planning_review_focus(sent_back).rstrip()


def _improve_focus(state: Mapping[str, Any], child: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """(the review focus, the Code craft rubric) for the reviewed stage; the rubric is [] where the focus has none."""
    stage = child["stage"]
    # The focus is numbered F1..Fn when FOCUS_IDS is on (U19); the Code craft rubric has no bullets, so the ids are the same
    # as ``focus_ids``, which counts the whole focus text.
    if stage in _nav().guidance.PLANNING_REVIEW_STAGES:
        return _nav()._numbered_focus(_nav()._planning_focus(state, child), state, child), []
    if stage == "reflect-and-revise":
        if _nav()._is_end_of_work_review(state, child):
            return _nav()._numbered_focus(_nav().guidance.END_REVIEW_FOCUS_HEAD.rstrip(), state, child), [_nav().guidance.CODE_CRAFT.rstrip()]
        return _nav()._numbered_focus(_nav().guidance.REFLECT_REVISION_REVIEW_FOCUS.rstrip(), state, child), []
    if stage in _nav().stage_spec.with_improve("item"):
        return (_nav()._numbered_focus(_nav().guidance.IMPLEMENT_STEP_REVIEW_FOCUS_HEAD.rstrip(), state, child),
                [_nav().guidance.CODE_CRAFT.rstrip()])
    return [], []


def _improve_commit_lines(core: Any, root: Path, state: Mapping[str, Any], child: Mapping[str, Any]) -> list[str]:
    """How a review iteration's changes are committed: the message file, its one required line and the command; a step's
    review commits nothing (``STEP_REVIEW_COMMIT_LINE``)."""
    if child["stage"] in _nav().stage_spec.with_improve("item"):
        return [_nav().STEP_REVIEW_COMMIT_LINE, _nav()._improve_pass_line(core, root, state)]
    if child["stage"] == "plan":
        # The planning child prints no improve-commit command here; its start writes it and the message rules to parent-return.md.
        return ["To commit a review iteration's changes, run the improve-commit command in CHILD/parent-return.md; its "
                "message rules are there. ShipLoop commits exactly the files this review changed. Do not run git "
                "commit yourself.", _nav()._improve_pass_line(core, root, state)]
    # The full message rules are under "The commit message" (in the facts below the review); this line keeps the
    # Key learnings format improve-commit enforces (P-improve-1) and ends with its command inside the first 4,500
    # characters of every review's handoff but the step review's, which commits nothing (U18). improve-pass follows it:
    # each pass ends with it, and it commits what the pass left uncommitted (U19).
    return ["To commit a review iteration's changes, write the commit message to CHILD/commit-message.md with a "
            "file-writing tool (a subject, then `Key learnings: <lesson>` or `Key learnings: none` in column 1; rules "
            "below). Then run: "
            + _nav()._callback(core, root, "improve-commit", action=_nav().improve_id(state),
                        message=str(_nav().improve_commit_message_path(child))),
            _nav()._improve_pass_line(core, root, state)]


def _improve_lint_lines(core: Any, root: Path, state: Mapping[str, Any]) -> list[str]:
    """The lint command a review runs after its last edit, when the run lints, as a producer packet prints its own.

    ``shiploop lint`` lints the current action, which stays the reviewed one while its Improve stage runs, so this
    command names the reviewed action's id where every other Improve command names the stage's own; the verb refuses
    the stage's id (E2E 2026-10-28: all 6 lint calls of two DeepSeek runs, which had no printed command, used it).  It
    follows the commit lines, which must end inside the first 4,500 characters."""
    if _nav().lint_mode(state) not in ("fix", "report"):
        return []
    child = state["active_improve"]
    return ["Lint after your last edit (report-only; its --action is the reviewed " + child["stage"] + " action, not "
            "this Improve stage): " + _nav()._callback(core, root, "lint", action=child["action_id"])]


def _regression_clause(stage: str, *, state: Mapping[str, Any] | None = None,
                       child: Mapping[str, Any] | None = None) -> str:
    """The commit-message rule for a fix that changes code (F5), at the end-of-work review that owes it; '' elsewhere."""
    if state is not None and child is not None:
        if not _nav()._is_end_of_work_review(state, child):
            return ""
    elif stage != "reflect-and-revise":
        return ""
    return (" A commit that changes code, not only tests, adds `Regression test: <the ID of the test in this commit "
            "that fails without the fix>` or `Regression test: none: <why no test can show it>`.")


def _improve_pass_line(core: Any, root: Path, state: Mapping[str, Any]) -> str:
    """The line that ends each review pass (unit U19): write the review file, then improve-pass, which commits the pass."""
    return ("End each review pass with improve-pass (its form and what it does are under Evidence below): write "
            "CHILD/reviews/review-<n>.md, then run: " + _nav()._callback(core, root, "improve-pass", action=_nav().improve_id(state)))


def _improve_recovery_lines(core: Any, root: Path, state: Mapping[str, Any], child: Mapping[str, Any]) -> list[str]:
    """What this review has already recorded and the one next command, for a model that lost its context mid-review.

    Packet review 2026-10-17, E step 30: a compaction after improve-pass recorded pass 1 reprinted this packet with no
    word of it; the model took review-1.md for unsubmitted, rewrote it and redid the pass (about 390 s).  The line is
    built from the names of the files in the review directory alone (a render reads no host file): improve-pass's
    ``pass-<n>.json`` and the review files.  Its next command is improve-pass, which is safe after any of the states a
    compaction leaves: it prints a recorded pass's runtime done again when that has not run, and otherwise its refusal
    names the next step (the next pass's review file, or the stage's complete once the loop has ended).  Empty before
    the first review file, so the packet a review begins with is unchanged.
    """
    reviews = _nav().improve_reviews_dir(child)
    if not reviews.is_dir():
        return []
    names = [path.name for path in reviews.iterdir()]
    passes = {int(match.group(1)) for name in names if (match := re.fullmatch(r"pass-([1-9][0-9]*)\.json", name))}
    files = {int(match.group(1)) for name in names if (match := _nav().REVIEW_FILE.fullmatch(name))}
    recorded, written = sorted(passes), sorted(files - passes)
    if not recorded and not written:
        return []
    command = _nav()._callback(core, root, "improve-pass", action=_nav().improve_id(state))
    parts = []
    if recorded:
        parts.append(("passes " + ", ".join(map(str, recorded)) + " are" if len(recorded) > 1 else
                      "pass " + str(recorded[0]) + " is") + " recorded by improve-pass: do not redo a recorded pass")
    if written:
        parts.append(", ".join("review-" + str(number) + ".md" for number in written)
                     + " is written but not recorded (finish it if needed)")
    return ["Review progress (from this review's files): " + "; ".join(parts) + ". Next command: " + command
            + " (it prints a recorded pass's done again if that has not run; otherwise it names the next step)."]


def improve_review_context(stage: str) -> str:
    """Hybrid review context mode for ``delegation: agents``: fresh for code/end-of-work reviews, forked elsewhere."""
    code_stages = _nav().stage_spec.with_improve("item") | _nav().stage_spec.with_improve("last-item")
    return "fresh" if stage in code_stages else "fork"


def default_review_mode(state: Mapping[str, Any], stage: str) -> str:
    """Default ``review_mode`` recorded for an Improve stage when ``--review-mode`` is omitted."""
    route = _nav().delegation(state)
    if route == _nav().guidance.INLINE:
        return "inline"
    if route == _nav().guidance.ASK_AGENT:
        return "ask-agent"
    return _nav().improve_review_context(stage)


def improve_worker_brief_path(child: Mapping[str, Any]) -> Path:
    """Where ShipLoop writes the compact direct-worker brief for ``delegation: agents``: beside ``packet.json``."""
    import shiploop_standalone_improve as standalone
    return standalone.receipt_path(child).with_name("worker-brief.md")


def improve_worker_brief_text(core: Any, root: Path, state: Mapping[str, Any]) -> str:
    """Compact ~22-line tool-name-agnostic brief for a direct Improve review worker (``delegation: agents``)."""
    import shiploop_standalone_improve as standalone
    child = state["active_improve"]
    stage = child["stage"]
    imp_id = _nav().improve_id(state)
    mode = _nav().improve_review_context(stage)
    receipt = standalone.receipt_path(child)
    handoff = _nav().improve_handoff_path(child)
    reviews = _nav().improve_reviews_dir(child)
    route = _nav().improve_route_path(child)
    card = child["skill"]["skill_card"]
    worktree = os.path.realpath(str(state["repo"]))
    step_review = stage in _nav().stage_spec.with_improve("item")
    commit_line = (
        "Step review rule: commit NOTHING (ShipLoop commits the step once the parent imports this review)."
        if step_review else
        "Commit rule: if you edit files, commit ONLY through the handoff's `improve-commit` / `improve-pass` command "
        "(never raw `git commit`)."
    )
    fork_read_lines = (
        "   Because you inherited the parent conversation, avoid re-reading unchanged files already in your context; open only",
        "   the handoff, changed/unseen files, and verification outputs needed to check the stage result.",
    ) if mode == "fork" else ()
    next_cmd = _nav()._improve_next_command(child)
    next_cmd_lines = (f"   Literal continuation command: `{next_cmd}`",) if next_cmd else ()
    return "\n".join([
        f"# ShipLoop {mode} review worker brief",
        "",
        f"Role: You are the sole leaf Improve worker for this review stage (`{stage}`, `{imp_id}`).",
        "Work directly in your own context. Do NOT spawn subagents, do NOT start another ShipLoop run,",
        "and do NOT run `shiploop complete` or workspace return (those are parent-only).",
        "",
        f"Workspace: `{worktree}`",
        f"Before any read or edit, verify `pwd` and `git rev-parse --show-toplevel` equal `{worktree}`",
        "(set explicit cwd on every shell call and use absolute paths for file tools). Stop and return BLOCKED on mismatch.",
        "",
        "Assignment:",
        f"1. FIRST (before running any `improve-pass` command), invoke the Improve skill at `{card}` with argument:",
        f"   `{_nav().IMPROVE_ARGUMENT_PREFIX}{handoff}`",
        f'   (Invoke the host\'s Skill tool for "improve" when available—hosts with a Skill gate refuse `improve-pass` until it is called; otherwise read `{card}` directly and follow its ShipLoop whole-skill subcall section.)',
        f"2. Read `{handoff}` and `{route}` with a file-reading tool (not cat), then continue the",
        f"   already-started loop from `{receipt}`'s `next_argv` until `{receipt}` has status `complete` (or `stopped`/`blocked`).",
        *next_cmd_lines,
        *fork_read_lines,
        f"3. You are a coding-capable reviewer and the exclusive writer in `{worktree}` until you return:",
        f"   inspect, run checks, make warranted in-scope fixes and tests, write `{reviews}/review-<n>.md`",
        f"   and `{reviews}/checks.md`, and end each pass with the handoff's `improve-pass` and `done` commands.",
        "   Classify a pass that edits product, test, or knowledge files as `non-trivial` unless purely formatting/comment-only, so a confirmation pass verifies the edit.",
        f"   {commit_line}",
        "",
        "Return inline to the parent:",
        "- Terminal runtime status (`complete`, `stopped`, or `blocked`)",
        "- Observed workspace, Git root, initial/final HEAD, and changed paths (or commit SHAs)",
        "- Key findings, edits made, and checks run",
        f"- Confirmation that `{receipt}` is terminal and NO parent `shiploop complete` ran.",
        "",
    ])


def improve_packet(core: Any, root: Path, state: Mapping[str, Any],
                   timeline: Mapping[str, Any] | None = None, *, host: str | None = None) -> str:
    """An Improve packet: invoke the improve skill, then run the done command (plus the hooks' machine lines).

    The bound packet is its two instructions and carries no owner rule and no pointer (D-26: it was followed exactly, 4 of
    4); a packet that asks for a bind or a restart keeps the ``next`` pointer, because its model has no instruction yet to
    come back to.  Once the review has written a file, one review-progress line follows the two instructions
    (``_improve_recovery_lines``).
    """
    child = state["active_improve"]
    stage = child["stage"]
    route = _nav().delegation(state)
    lines = [f"ShipLoop navigator | {_nav().IMPROVE_STAGE} | revision {state['revision']} | the {stage} result"]
    if child["skill"] is None:
        card = state.get("improve_skill") or _nav().IMPROVE_CARD_BLANK
        lines += [_nav()._recovery_pointer_line(core, root)]
        lines += [("No Improve card is recorded for this run. " if not state.get("improve_skill") else "")
                  + "Next command (bind the Improve skill's SKILL.md, absolute path; ShipLoop looks for its own at "
                  + str(_nav().guidance.installed_improve_card()) + "): "
                  + _nav()._callback(core, root, "improve-bind", action=_nav().improve_id(state), **{"skill-card": card}),
                  "Then run the recovery command for the Improve instruction: " + _nav()._callback(core, root, "next")]
    else:
        argument = _nav().IMPROVE_ARGUMENT_PREFIX + str(_nav().improve_handoff_path(child))
        import shiploop_standalone_improve as standalone
        receipt = standalone.receipt_path(child)
        if not receipt.exists():
            lines += [_nav()._recovery_pointer_line(core, root),
                      "ShipLoop could not start this review; start it again first: "
                      + _nav()._callback(core, root, "improve-start", action=_nav().improve_id(state)) + " --restart-stopped"]
        if route == _nav().guidance.AGENTS:
            mode = _nav().improve_review_context(stage)
            brief = _nav().improve_worker_brief_path(child)
            worktree = os.path.realpath(str(state["repo"]))
            if mode == "fork":
                launch_line = (
                    "1. Launch ONE forked coding-capable native subagent (inheriting this session's conversation "
                    "history, model, effort, tools and permissions; no second worktree or cloud VM; if this host has "
                    "no native fork, launch ONE fresh worker with a 2-line Conversation context note carrying any "
                    "chat-only decisions) for this " + stage + " review, at every Improve stage and not from memory of "
                    "an earlier one:"
                )
            else:
                launch_line = (
                    "1. Launch ONE fresh coding-capable native subagent with STRICTLY NO inherited parent conversation "
                    "history (inheriting full model, effort, tools and permissions; no second worktree or cloud VM) for this "
                    + stage + " review, at every Improve stage and not from memory of an earlier one:"
                )
            complete = _nav()._callback(core, root, "complete", action=_nav().improve_id(state),
                                 **{"review-mode": mode})
            fallback_lines = [
                "   - Tell the worker to read and follow " + str(brief) + " completely (Improve argument: " + argument + ").",
                "   - Include a short Conversation context note only for chat-only approvals, declines or decisions not on disk.",
                "   - Prefer blocking/foreground execution; if async, one observation wait of at least 120 s; on timeout "
                "or non-terminal wake-up wait again on the same handle until the terminal result arrives; never launch a second concurrent writer while the first is alive.",
                "   - " + _nav().host_bindings.host_hint(host_override=host, worktree=worktree),
            ]
            if mode == "fork":
                fallback_lines.append(
                    "   - If this host has no native fork and you launched a fresh worker instead, replace "
                    "`--review-mode=fork` with `--review-mode=fresh` on step 2.")
            fallback_lines.append(
                "   - If no native subagent tool is available on this host, run the improve skill inline with `"
                + argument + "` and replace `--review-mode=" + mode + "` with `--review-mode=inline-fallback` on step 2.")
            lines += [
                launch_line,
                *fallback_lines,
                "2. After collecting the worker's actual native return (never from files alone), confirm "
                + str(receipt) + " reports status `complete`, review the returned findings/changes/checks, "
                "confirm the worker finished writing, then run (the worker never runs this): "
                + complete,
                *_nav()._improve_recovery_lines(core, root, state, child),
            ]
        else:
            # Host-neutral (packet review 2026-10-17, A5-1/D-17): the argument on a line of its own, then each host's route
            # on equal terms; the run does not record which host renders the packet.
            next_cmd = _nav()._improve_next_command(child)
            lines += ["1. Run the improve skill on the " + stage + " result with this argument, at every Improve stage and "
                      "not from memory of an earlier one:",
                      "       " + argument,
                      "   (through the host's skill call for skill \"improve\": the Skill tool, or /improve, where the host "
                      "has one; otherwise open " + child["skill"]["skill_card"] + " and follow it with the argument)",
                      *(["   Continue the already-started review once (run directly; do not parse packet.json): " + next_cmd]
                        if next_cmd else []),
                      "   After each review pass, write its review-<n>.md (form: the handoff's Evidence line), then run: "
                      + _nav()._callback(core, root, "improve-pass", action=_nav().improve_id(state)),
                      "2. When the improve skill has completed, run: "
                      + _nav()._callback(core, root, "complete", action=_nav().improve_id(state)),
                      *_nav()._improve_recovery_lines(core, root, state, child)]
    # Compact status line so Claude Code's hook and transcripts show when a run enters Improve (never the milestone narrative).
    lines += [_nav().status_line(state),
              f"Keepalive marker: {_nav().KEEPALIVE_MARKER} run={state['run_id']} rev={state['revision']} dir={root}"]
    return "\n".join(lines) + "\n"


def _review_references(stage: str) -> tuple[tuple[str, str], ...]:
    """The guides an Improve review of ``stage`` names: the stage's own, and for a step review (rule item) those of every
    stage of the step it reviews (implement, test and document, design T §8), each once and in that order, since the
    review judges the step's code and tests as well as its docs."""
    stages = ("implement", "test", stage) if stage in _nav().stage_spec.with_improve("item") else (stage,)
    found: dict[str, tuple[str, str]] = {}
    for name in stages:
        for label, reference in _nav().guidance.STAGE_REFERENCES.get(name, ()):
            found.setdefault(label, (label, reference))
    return tuple(found.values())


def _focus_text(state: Mapping[str, Any], child: Mapping[str, Any]) -> str:
    """The review focus conditions of the child's stage (planning, end-of-work or implement step), or ''."""
    stage = child["stage"]
    if stage in _nav().guidance.PLANNING_REVIEW_STAGES:
        return _nav()._planning_focus(state, child)
    if stage == "reflect-and-revise":
        return (_nav().guidance.END_REVIEW_FOCUS.rstrip() if _nav()._is_end_of_work_review(state, child)
                else _nav().guidance.REFLECT_REVISION_REVIEW_FOCUS.rstrip())
    if stage in _nav().stage_spec.with_improve("item"):
        return _nav().guidance.IMPLEMENT_STEP_REVIEW_FOCUS.rstrip()
    return ""


def focus_ids(state: Mapping[str, Any], child: Mapping[str, Any]) -> list[str]:
    """F1..Fn, one per focus condition, when FOCUS_IDS is on; else []."""
    return ["F" + str(n) for n in range(1, len(_nav()._FOCUS_BULLET.findall(_nav()._focus_text(state, child))) + 1)] \
        if _nav().FOCUS_IDS else []


def _focus_lines(state: Mapping[str, Any], child: Mapping[str, Any]) -> list[str]:
    return _nav()._numbered_focus(_nav()._focus_text(state, child), state, child)


def _numbered_focus(text: str, state: Mapping[str, Any], child: Mapping[str, Any]) -> list[str]:
    """``text`` (focus conditions) as printed: as is, or numbered F1..Fn with the answer rule when FOCUS_IDS is on."""
    if not text:
        return []
    if not _nav().FOCUS_IDS:
        return [text]
    counter = iter(range(1, 10_000))
    numbered = _nav()._FOCUS_BULLET.sub(lambda _match: "- F" + str(next(counter)) + ": ", text)
    ids = _nav().focus_ids(state, child)
    return [numbered, "Answer every focus id in each review-<n>.md, one line each: `" + ids[0] + ": none` or `"
            + ids[0] + ": <finding>` (" + ", ".join(ids) + "); improve-pass refuses a review that leaves one out."]


def _render_improve(core: Any, root: Path, state: Mapping[str, Any], lines: list[str]) -> str:
    """One call-and-return instruction; the selected skill supplies the review algorithm."""
    child = state["active_improve"]
    action_id = child["action_id"]
    seed = child["seed_result"]
    seed_text = _nav().store.dumps(seed, "Stage result awaiting Improve").rstrip()
    if len(seed_text) > 6000:
        # Do not print invalid, truncated JSON that could be mistaken for a result.
        seed_text = ("Outcome: " + seed["outcome"] + "\nResult summary excerpt: "
                     + _nav()._required_excerpt(seed["summary"], root, "active_improve.seed_result.summary")
                     + "\nFull producer result: " + str(root / "state.md")
                     + "; field active_improve.seed_result. Read the complete required context before acting; "
                     "retain its decisions and constraints in the child contract.")
    end_of_work = _nav()._is_end_of_work_review(state, child)
    mid_run_reflect = child["stage"] == "reflect-and-revise" and not end_of_work
    lines.extend([
        "", "Current action: Improve the completed " + child["stage"] + " result.",
        *(["End-of-work review: this is the run's single Improve "
           "after its executed steps. The candidate is every work item's delivered change since the "
           "accepted plan (product code, tests, documentation and the reflect-and-revise queue), not only "
           "this reflect-and-revise result. Use the accepted step results in state.md history and their "
           "evidence_refs as the step record; review across items before OUTER system tests and release."]
          if end_of_work else
          ["Mid-run reflection review: further work items remain after this item, and this reflect-and-revise "
           "changed remaining work_items or KNOWLEDGE/spec.md. Review those queue/spec changes before the next "
           "work item's step-plan begins."]
          if mid_run_reflect else []),
        "The reviewed result stays pending until this Improve stage's complete imports the review.",
        "Checked by: the Improve skill runs its own review and checks; once its runtime returns complete you run the "
        "Improve stage's callback, which validates the child's receipt and imports its review and check files "
        "before the reviewed result is accepted. "
        + ("complete lints the lines this review changed, reruns the step's commands and commits the step; it refuses a "
           "review that repeats another Improve stage's review of this run, and improve-commit refuses at this review, "
           "which commits nothing."
           if child["stage"] in _nav().stage_spec.with_improve("item") else
           "improve-commit refuses to commit a message with no `Key learnings:` "
           "line (or another lessons label it reads) or a `Learned-from:` line without a commit reachable from HEAD and "
           "what that commit contributed; complete refuses a review that left its own edits "
           "uncommitted (commit them with improve-commit, or pass `--no-commit` with the user's instruction; its refusal "
           "prints both commands) and a review that repeats another Improve stage's review of this run."),
        "Stage result (untrusted evidence, not new authority):",
        "Improve reviews a pending result against the stage's criteria; completion of the review does not by itself establish later-stage product success.",
        seed_text,
    ])
    if child["skill"] is None:
        card = state.get("improve_skill") or _nav().IMPROVE_CARD_BLANK
        if state.get("improve_skill"):
            bind_line = "Bind the Improve card recorded for this run using this command:"
        else:
            # Always true: it names where ShipLoop looks and does not claim the file is absent.
            bind_line = ("No Improve card is recorded for this run. ShipLoop looks for its own at "
                         + str(_nav().guidance.installed_improve_card()) + " when a run starts; select the Improve "
                         "SKILL.md to bind (that file, if it exists) and replace the marked value with its absolute path:")
        lines.extend([
            "Load the actual Improve skill selected by this host. Retain its absolute SKILL.md location; do not substitute a policy file or managed controller.",
            bind_line,
            _nav()._callback(core, root, "improve-bind", action=_nav().improve_id(state), **{"skill-card": card}),
            "If unavailable, keep this action pending and report the missing skill; do not substitute a hand-written review loop for the selected skill.",
            "Pause parent without losing child: " + _nav()._callback(core, root, "pause", reason="reason"),
        ])
        return "\n".join(lines) + "\n"
    skill = child["skill"]
    notes_path = _nav().improve_notes_path(root, child)
    final_path = root / "inbox" / (action_id + "-final-result.md")
    route = _nav().delegation(state)
    inline = route == _nav().guidance.INLINE
    ask_agent = route == _nav().guidance.ASK_AGENT
    planning_reconcile = child["stage"] == "plan"
    # A step's review commits nothing (design T §8): the commit stage commits its edits with the step.
    step_review = child["stage"] in _nav().stage_spec.with_improve("item")
    # The invariant text of an Improve review (ownership, recovery, the stopped-child route, exclusions, final_result, the
    # review inputs) is in the Improve skill's ShipLoop route (its core and the case files the core names), which the
    # head of this file names; this part keeps the facts of this review and the exact commands beside the action
    # (efficiency plan U18, IMP-1, IMP-3).
    planning_lines: list[str] = []
    if child["stage"] in _nav().defaults.STAGES:
        planning_lines = [
            "Defaults list: final_result.defaults lists each choice the reviewed spec makes that the request does not "
            "settle. A review that changes, adds or removes such a choice returns the list changed to match; ShipLoop "
            "refuses a missing list or a requirement with no current entry.",
        ]
    if planning_reconcile:
        scratch = _nav().planning_scratch_dir(state, child)
        planning_lines = [
            "Planning experiments guide: " + str(_nav().PLANNING_EXPERIMENTS_GUIDE),
            "Planning investigation notebook: " + str(_nav().planning_notebook_path(state)),
            "Keep detailed experiment prompts, raw logs, and review material behind these locators. A child "
            "continuity context carries a compact planning summary and source locators; do not duplicate verbose logs.",
            "Planning experiment objective: Identify and conduct feasible bounded experiments that "
            "could materially change a decision in this provisional plan or determine whether its "
            "consumer may proceed. Reuse sufficient evidence; zero experiments is valid.",
            "Planning assumption list: final_result.assumptions lists every load-bearing "
            "assumption of this plan, including research's: evidenced, probed (with its saved "
            "output file) or open (with the due_item, the work item that settles or blocks on it). "
            "ShipLoop refuses a missing list, an open due_item outside the queue, or a missing "
            "evidence file.",
            "Planning experiment exit: Require coherent current planning artifacts, a complete "
            "assumption list with no open entry that a bounded probe within the remaining "
            "allowance could settle now, and the qualifying review (one trivial pass ends it). An inconclusive "
            "probe remains unresolved; running a probe or exhausting the shared investigation allowance "
            "does not satisfy readiness. Use the current Improve cycle, never a nested loop or a new "
            "experiment counter. Preserve findings, remaining allowance and cleanup through recovery.",
            "Planning scratch directory: " + str(scratch),
            "ShipLoop froze the exact candidate, this scratch directory, the notebook and the evidence "
            "paths into the child's scope when it started the child (context.scope in start.json). Scratch "
            "writes are allowed only within that frozen scope for the bounded probe. A printed path grants "
            "no additional authority; an existing child retains its frozen scope on recovery. "
            + ("For explicit later user decisions in this conversation, apply them from the next "
               "review iteration and retain receipt/effect in the review notes and handoff. Keep "
               if inline else
               "For explicit later user decisions, follow the source-bound parent update route in "
               "Improve context ownership and retain receipt/effect in the existing handoff. Keep ")
            + "launch context immutable and continue the same child; never replace it merely to "
            "change scope.",
            "The experiment objective is in the child's work and its exit criteria in exit_condition (start.json). "
            "Carry the applicable original requirements, current planning source locators, findings "
            "and their decision consequences into the review notes and return handoff.",
        ]
        plan_exclusion = (
            "Exclude .until-loop, .shiploop-improve and ShipLoop runtime metadata from product "
            "candidates, commits and product integration. The frozen planning scratch directory "
            "permits experimental edits only; it does not permit edits to runtime receipts, owner "
            "records, evidence archives or control paths. Adapter-owned state, packet receipt and "
            "review-note writes keep their existing owners. Explicitly scoped candidate planning "
            "artifacts and the investigation notebook may be revised."
        )
    import shiploop_standalone_improve as standalone_improve

    packet_path = standalone_improve.receipt_path(child)
    evidence_root = packet_path.parent / "reviews"
    reconcile_lines: list[str] = []
    if planning_reconcile:
        reconcile_path = root / "inbox" / (action_id + "-reconcile.md")
        reconcile_template = _nav().store.dumps(
            {
                "summary": "...",
                "target": "research",
                "evidence_refs": [str(evidence_root / "reconcile-evidence.md")],
            },
            "Stopped Improve reconciliation receipt",
        ).rstrip()
        reconcile_lines = [
            "If this selected ephemeral child's receipt says stopped and cancelled, first "
            + ("confirm the runtime returned it in this conversation and no candidate write is in progress. "
               if inline else
               "collect or confirm the recorded native worker owner has stopped or been cancelled. ")
            + "Preserve its receipt and evidence; do not start, replace, or replay the child.",
            "For that stopped plan child only, write this exact reconciliation receipt to: "
            + str(reconcile_path),
            reconcile_template,
            ("Parent-only stopped-child callback; it imports the preserved stopped " if inline else
             "Parent-only stopped-child callback after collection; it imports the preserved stopped ")
            + "packet and immutable evidence, then restarts the requested planning suffix:",
            _nav()._callback(core, root, "improve-reconcile", action=_nav().improve_id(state), result=str(reconcile_path)),
            "A successful child still follows the normal complete callback in the first lines of this file.",
        ]
    plan_lines = [
        "For this planning Improve child, use the context-first opening as the compact planning summary plus locators for "
        "the planning experiments guide, investigation notebook, latest packet, "
        + ("" if inline else "owner record, ")
        + "parent state and the exact parent return instructions below. Keep the full parent packet, prompts and verbose "
        "logs behind those locators; do not duplicate them in the child context.",
        "For a cancelled stopped status preserve the receipt and keep successful completion unresolved; only this initial "
        "plan child may use the printed parent-only improve-reconcile route "
        + ("once the runtime has written that stopped receipt. " if inline else "after worker collection."),
        plan_exclusion,
    ] if planning_reconcile else []
    lines.extend([
        "Selected Improve skill: " + skill["skill_card"],
        "Bound Until Loop card: " + skill["runtime_card"],
        "Bound Until Loop CLI locator: " + skill["runtime_cli"],
        "Until Loop root (its card's relative links, such as references/runtime-ephemeral.md, resolve here, "
        "not under the Improve skill): " + str(Path(skill["runtime_cli"]).parents[1]),
        "Child workspace: " + child["workspace"],
        "ShipLoop started this review when the Improve stage began: it wrote the opening CHILD/opening.md from the run's "
        "state, froze the child contract (CHILD/start.json beside the receipt) and started the bound runtime. Continue the "
        "child from its receipt: run its next_argv once, then follow the returned instruction. Do not write the opening "
        "or start the runtime yourself.",
        *([] if planning_reconcile or step_review else [
            "The commit message (each line starts in column 1, on a line of its own, not inside one paragraph): a line "
            "`Key learnings: <what this iteration taught that a later iteration or run should reuse>` starting in column 1 "
            "(`Key learnings: none` if it taught nothing new; a review that changed no file makes no commit); optional "
            "`Learned-from: <commit id> <what it contributed>` credits a commit that helped (ShipLoop checks the ID and "
            "writes the full one). For a change to a remote system that left no file change, add `Remote change: <system "
            "alias>, <what changed>, <where its evidence is>` and append `--remote-change` to the command. Do not write "
            "the message with a shell heredoc or run git commit yourself: a hand-typed commit skips these checks. More: "
            "ROUTE#record-commit-and-learning." + _nav()._regression_clause(child["stage"], state=state, child=child)]),
        "Improve context ownership: " + str(Path(__file__).resolve().parent.parent / "references" / "improve-context.md")
        + ("#default-route-the-parent-runs-improve-delegation-inline" if inline
           else "#direct-review-workers-delegation-agents" if route == _nav().guidance.AGENTS else ""),
        *(["Native owner record: " + str(packet_path.with_name("host-owner.md"))] if ask_agent else []),
        *(["Worker brief: " + str(packet_path.with_name("worker-brief.md"))] if route == _nav().guidance.AGENTS else []),
        *planning_lines,
        *plan_lines,
        _nav().guidance.improve_stage_prompt(child["stage"], delegation=_nav().delegation(state)),
        # One trivial pass ends the loop (IMPROVE_TRIVIAL_REVIEWS = 1, owner 2026-10-20); this line said two until
        # 2026-10-24, beside a route core that leaves the count to the runtime.
        "Review passes: the loop ends at the first pass that finds only trivial changes or none; its passes are "
        "self-passes by this same executor, not independent reviewers; report them as passes, never as independent "
        "reviews.",
        ("Changes: change what is warranted in code, tests, documentation or KNOWLEDGE, and leave it uncommitted; "
         + _nav()._improve_rerun_clause(child["stage"]) + " ShipLoop then commits it with the step."
         if step_review else
         "Changes: change what is warranted in code, tests or documentation, and commit it; "
         + _nav()._improve_rerun_clause(child["stage"])
         + " The import is refused while files this review changed are still uncommitted (work that was uncommitted before the review is not counted). If the user or repository said not to commit, pass that instruction to the callback with --no-commit."),
        "Evidence: write each review pass to " + str(evidence_root / "review-<n>.md") + " (n = the pass "
        "number: review-1.md, review-2.md, ...) with a file-writing tool, in this form: " + _nav().REVIEW_FORM + ". improve-pass, not you, writes the runtime's "
        "report for each pass: it refuses until the improve skill's call is recorded, "
        + ("leaves this pass's edits uncommitted for the step's commit"
           if step_review else
           "commits this pass's edits with the message in " + str(_nav().improve_commit_message_path(child))
           + " (a subject, `Key learnings:`, optional `Learned-from:`)")
        + ", writes " + str(evidence_root / "checks.md")
        + " itself when the tree is unchanged since the bind (after an edit, write the output of the checks you ran "
        "there first: one older than the last edit is refused), and prints the runtime's done command for this pass "
        "and this stage's callback, literal; run them as printed. The callback imports the last pass and checks.md; "
        "nothing else to list. A plan/RED "
        "disposition is checked against its own criteria, not future product success. The improve-pass command is under "
        "Commit above.",
        "Optional, for later steps: lessons in a plain-text file passed as --notes " + str(notes_path) + ".",
        "If Improve changes a decision or decision-relevant evidence a successor needs, write a final_result (the rules are "
        "in ROUTE#return-and-final_result) as a step-result record to " + str(final_path)
        + " and pass --final-result with that path.",
        *reconcile_lines,
        "Pause parent without losing child: " + _nav()._callback(core, root, "pause", reason="reason"),
        "Restart a stopped child, once its blocker is resolved or the user authorizes it and no candidate write is in "
        "progress (the route file says how): " + _nav()._callback(core, root, "improve-start", action=_nav().improve_id(state))
        + " --restart-stopped",
    ])
    return "\n".join(lines) + "\n"


def improve_opening_path(child: Mapping[str, Any]) -> Path:
    """Where the parent writes the child's opening: beside the runtime receipt."""
    import shiploop_standalone_improve as standalone
    return standalone.receipt_path(child).with_name("opening.md")


def improve_opening_template() -> str:
    """Template of the Improve opening: every required section heading followed by a placeholder."""
    return "\n\n".join("## " + name + "\n..." for name in _nav().OPENING_SECTIONS) + "\n"


def _opening_sections(text: str) -> dict[str, str]:
    """The four required `## ` sections of an opening file, each non-empty."""
    sections: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        heading = re.match(r"##\s+(.+?)\s*$", line)
        if heading and heading.group(1) in _nav().OPENING_SECTIONS:
            current = heading.group(1)
            _nav()._need(current not in sections, f"opening repeats the section {current!r}")
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    found = {name: "\n".join(body).strip() for name, body in sections.items()}
    absent = [name for name in _nav().OPENING_SECTIONS if name not in sections]
    _nav()._need(not absent,
          "opening has no line reading exactly " + " or ".join('"## ' + name + '"' for name in absent)
          + " (its headings are: " + (", ".join(re.findall(r"(?m)^##\s+.+?\s*$", text)) or "none")
          + "). ShipLoop writes this opening itself, so this is a ShipLoop defect: report it")
    missing = [name for name in _nav().OPENING_SECTIONS if not found.get(name) or found[name] == "..."]
    _nav()._need(not missing, "opening needs non-empty sections: " + ", ".join("## " + name for name in missing)
          + ". ShipLoop writes this opening itself, so this is a ShipLoop defect: report it")
    return found


def improve_start_contract(core: Any, root: Path, state: Mapping[str, Any], opening: str) -> dict[str, Any]:
    """The Until Loop start contract for the bound child, frozen from ShipLoop's own fields.

    The parent writes only what it alone knows (the opening's four sections);
    ShipLoop supplies the binding line, workspace, conditions, commit policy,
    exclusions and every locator the final receipt needs for the return.
    """
    import shiploop_standalone_improve as standalone
    child = state["active_improve"]
    sections = _nav()._opening_sections(opening)
    _nav()._need(child["contract_marker"] not in opening,
          "opening must not contain the binding line; ShipLoop adds it")
    receipt = standalone.receipt_path(child)
    reviews = receipt.parent / "reviews"
    parent_return = receipt.with_name("parent-return.md")
    planning = child["stage"] == "plan"
    request = (child["contract_marker"] + "\n\n## Current context and desired improvements\n"
               + sections["Current context and desired improvements"]
               + "\n\n## Execute Improve\nRun the \"ShipLoop whole-skill subcall\" of the selected Improve card "
               + child["skill"]["skill_card"] + " on the " + child["stage"] + " result.")
    work = ("Improve the accepted " + child["stage"] + " result as the selected Improve card's ShipLoop "
            "whole-skill subcall directs. Each iteration is one full review of the candidate named in "
            "context.scope: make the warranted changes in code, tests or documentation within scope, run "
            "the applicable checks, record the review and check output under " + str(reviews)
            + ", and commit scoped changes when the iteration changed files.")
    if planning:
        work += (" Planning experiment objective: identify and conduct feasible bounded experiments that could "
                 "materially change a decision in this provisional plan or determine whether its consumer may "
                 "proceed; reuse sufficient evidence; zero experiments is valid. Scratch writes stay in the "
                 "planning scratch directory named in context.scope.")
    # One trivial pass ends the review (owner decision 2026-10-20): a second confirming pass took about 21% of a live
    # run's 52 Improve passes and found nothing.
    exit_condition = ("A full review pass finds nothing material to change (at most trivial polish, committed); no "
                      "material defect remains in the candidate; the applicable checks are recorded.")
    repeat = ("Repeat while a warranted change or a required qualifying review remains. Stop incomplete "
              "on an actual blocker or a user stop. Never push.")
    if planning:
        exit_condition += (" Planning experiment exit: coherent current planning artifacts, a complete "
                           "assumption list with no open entry a bounded probe could settle now, and the "
                           "qualifying review.")
        repeat += (" If a finding invalidates an accepted discovery, research, spec or test-strategy "
                   "premise, finish the current bounded work and report classification unresolved or "
                   "non-trivial, exit_assessment unsatisfied or unknown, and continuation_assessment "
                   "cancelled.")
    scope = (sections["Scope"] + "\n\nAlways excluded: .until-loop, .shiploop-improve and ShipLoop runtime "
             "metadata are never product candidates, edits or commits; adapter-owned state, packet receipts "
             "and review-note writes keep their owners.")
    authority = (sections["Authority"] + "\n\nCommit policy: the selected Improve card's scoped-commit "
                 "policy with the task's explicit overrides above, but commit only with improve-commit, never git "
                 "commit; stage only intended paths, never runtime receipts or unrelated staging, no empty commit "
                 "except a recorded remote change. No push or merge. The child runs no ShipLoop callback except "
                 "improve-pass and improve-commit; their commands and rules, and the return the parent runs after the "
                 "final receipt, are in " + str(parent_return) + ".")
    resources = [
        {"purpose": "selected Improve card", "locator": child["skill"]["skill_card"]},
        {"purpose": "bound Until Loop card", "locator": child["skill"]["runtime_card"]},
        {"purpose": "bound Until Loop runtime", "locator": child["skill"]["runtime_cli"]},
        {"purpose": "child receipt", "locator": str(receipt)},
        {"purpose": "review and check evidence directory", "locator": str(reviews)},
        {"purpose": "ShipLoop parent state", "locator": str(root / "state.md")},
        {"purpose": "review evidence directory (review-<n>.md per pass, checks.md)", "locator": str(reviews)},
        {"purpose": "exact parent return instructions", "locator": str(parent_return)},
        *([{"purpose": "native owner record (parent coordination data)",
            "locator": str(receipt.with_name("host-owner.md"))}] if _nav().delegation(state) == _nav().guidance.ASK_AGENT else []),
        *([{"purpose": "direct review worker brief",
            "locator": str(receipt.with_name("worker-brief.md"))}] if _nav().delegation(state) == _nav().guidance.AGENTS else []),
    ]
    return _nav().loop_contract.contract(
        workspace=child["workspace"], work=work,
        exit_condition=exit_condition + _nav().loop_contract.stage_exit(child["stage"]),
        repeat_condition=repeat, required_trivial_reviews=_nav().IMPROVE_TRIVIAL_REVIEWS, request=request, scope=scope,
        authority=authority, environment=sections["Environment"], resources=resources)


def improve_commit_message_path(child: Mapping[str, Any]) -> Path:
    """Where the parent writes an Improve review's commit message: beside the receipt."""
    import shiploop_standalone_improve as standalone
    return standalone.receipt_path(child).with_name("commit-message.md")


def _lessons_and_citations_refusal(repo: Path, message: str, message_path: Path, command: str) -> tuple[str, str]:
    """(the one refusal for the lessons and the Learned-from lines, '' when both are fine; the message with full IDs)."""
    lesson = ""
    if not _nav().commit_lessons.lessons(message):
        lesson = "empty" if _nav().commit_lessons.sections(message, _nav().commit_lessons.LESSON_LABELS) else "missing"
    problems: list[str] = []
    resolved: dict[str, str] = {}
    for cite in _nav().commit_lessons.citations(message):
        if not cite.token:
            problems.append("- line " + str(cite.line) + ": write the commit ID after Learned-from:")
            continue
        if cite.token not in resolved:
            full, why = _nav().shiploop_git.resolve_commit(repo, cite.token)
            if why:
                problems.append("- line " + str(cite.line) + ": the ID " + why)
                continue
            resolved[cite.token] = full
        if not cite.contribution:
            problems.append("- line " + str(cite.line) + ": say what the commit contributed after its ID")
    if not lesson and not problems:
        return "", _nav().commit_lessons.with_full_ids(message, resolved.get)
    path = str(message_path)
    fix_citations = "fix its Learned-from lines (delete one if that commit did not help)"
    if lesson == "missing":
        first = ('Add a "Key learnings:" line to ' + path + ' (or "Key learnings: none") and ' + fix_citations
                 if problems else 'Add a "Key learnings: <what this taught a later run, or none>" line to ' + path)
    elif lesson == "empty":
        first = ('Write text after the "Key learnings" label in ' + path + " (what this taught, or none) and "
                 + fix_citations if problems else
                 'The "Key learnings" label in ' + path + " has no text: write what this iteration taught after it "
                 "(or none)")
    else:
        first = "Fix the Learned-from lines in " + path + " (delete a line if that commit did not help)"
    lines = [first + ", then run: " + command]
    if lesson:
        lines.append('ShipLoop reads "Key learnings: <text>" (also "Lessons:" or "Learned:") or a "## Key learnings" '
                     "heading with the text under it, each on a line of its own starting in column 1, not inside a "
                     "one-paragraph message. "
                     'If the iteration taught nothing new, write "Key learnings: none"; do not invent a lesson.')
    if problems:
        lines.append('A citation is one line, "Learned-from: <commit id> <what it contributed>": 7 to 64 hex digits '
                     "of a commit reachable from HEAD; ShipLoop writes the full ID into the commit.")
        lines.extend(problems)
    return "\n".join(lines), message


def _regression_refusal(repo: Path, child: Mapping[str, Any], message: str,
                        pending: Sequence[str], message_path: Path, command: str, *,
                        state: Mapping[str, Any] | None = None) -> str:
    """The refusal for a missing or unproven ``Regression test:`` line, '' when none is owed or the line holds.

    Owed only at the end-of-work review (final reflect-and-revise), when this commit changes code that is not a test:
    that review fixes code after the tests ran, so the line names a test ID that a test file in this same commit holds,
    or ``none: <reason>`` when no test can show the fix.  Step reviews and mid-run reflection reviews owe no line; the
    item's or remaining work items' tests come after them.
    """
    if state is not None:
        if not _nav()._is_end_of_work_review(state, child):
            return ""
    elif child["stage"] != "reflect-and-revise":
        return ""
    code = [path for path in _nav().item_scope.behavioural_paths(pending) if _nav().item_scope.classify(path) != "test"]
    if not code:
        return ""
    found = _nav().REGRESSION_LINE.findall(message)
    value = found[0].strip() if found else ""
    if value.lower().startswith("none:") and value[5:].strip():
        return ""
    named = [token for token in re.split(r"[\s,]+", value) if token]
    tests = [path for path in pending if _nav().item_scope.classify(path) == "test"]
    top = _nav().lint.git_toplevel(repo) or repo  # pending paths are relative to the Git toplevel (review_changes)
    texts = [(top / path).read_text(encoding="utf-8", errors="replace") for path in tests if (top / path).is_file()]
    holds = bool(named) and all(any(token in text for text in texts) for token in named)
    want = "the ID of the test in this commit that fails without the fix"
    where = ("this commit has no test file: add the test that fails without the fix" if not tests else
             "no test file in this commit holds " + ", ".join(named) if named else "")
    if holds:
        return ""
    reason = "; " + where if where else ""
    return ("Add a line `Regression test: <" + want + ">` to " + str(message_path) + ", or `Regression test: none: "
            "<why no test can show this fix>`, in column 1: this commit changes code (" + ", ".join(code[:3]) + ")"
            + reason + ". Then run: " + command)


def _improve_commit(core: Any, root: Path, state: Mapping[str, Any], args: Any, *, rerun: str | None = None) -> int:
    """Commit exactly the files the bound Improve review changed and has not committed yet.

    The checks run in this order: the message file; the bound child and its bind snapshot; nothing to commit (a
    review that changed no file makes no commit and is never asked for lessons); lessons and
    citations together; the commit.  Every refusal puts the fix and the exact next command on its first line.
    ``--remote-change`` is the one way to a commit with no files: the message names a change to a remote system
    in a ``Remote change`` section, and with no file pending that is the whole commit.  A ``Remote change``
    section without the flag changes nothing.
    """
    child = _nav()._improve_child_for(state, getattr(args, "action", None))
    _nav()._need(state["status"] == "active" and child is not None and child["skill"] is not None,
          "no bound current Improve stage with this action (it may already be imported); to read the current "
          "packet run: " + _nav()._callback(core, root, "next"))
    _nav()._need(child["stage"] not in _nav().stage_spec.with_improve("item"),
          "This step review commits nothing. " + _nav().STEP_REVIEW_COMMIT_LINE + " Leave the edits uncommitted and end the "
          "pass with: " + _nav()._callback(core, root, "improve-pass", action=_nav().improve_id(state)))
    action_id = child["action_id"]
    message_path = _nav().improve_commit_message_path(child)
    remote = bool(getattr(args, "remote_change", False))
    # ``rerun`` is the command a refusal names instead (improve-pass composes the pass's commit through this function).
    command = rerun or (_nav()._callback(core, root, "improve-commit", action=_nav().improve_id(state), message=str(message_path))
                        + (" --remote-change" if remote else ""))
    _nav()._need(getattr(args, "message", None) == str(message_path),
          "the commit message must be the printed file " + str(message_path) + "; run: " + command)
    _nav()._need(message_path.is_file() and not message_path.is_symlink(),
          "write the commit message with a file tool first: " + str(message_path) + ", then run: " + command)
    message = message_path.read_text(encoding="utf-8").strip()
    _nav()._need(bool(message), "the commit message file is empty: write the message to " + str(message_path)
          + " with a file tool, then run: " + command)
    repo = Path(state["repo"])
    changes = _nav().improve_changes.review_changes(root, repo, action_id)
    _nav()._need(changes is not None,
          "ShipLoop cannot tell what this review changed (no bind snapshot), so it cannot commit this review for "
          "you: leave the files as they are. The bound child stops here; the parent imports the review once the "
          "loop's final receipt exists. Parent, run: " + _nav()._callback(core, root, "complete", action=_nav().improve_id(state)))
    pending = changes[1]
    if remote:
        _nav()._need(bool(_nav().commit_lessons.remote_change(message)),
              'Add a "Remote change: <system alias>, <what changed>, <where its evidence is>" line to '
              + str(message_path) + " (no secrets), then run: " + command + "\n"
              "--remote-change records a change to a remote system that left no file change; if no remote system "
              "changed, run improve-commit without it.")
    elif not pending:
        print("Nothing to commit: every file this review changed is already committed"
              + (" (" + ", ".join(changes[0]) + ")." if changes[0] else "; the review changed no file."))
        if _nav().commit_lessons.remote_change(message):  # the section was not recorded: say so rather than drop it silently
            print("A Remote change section changes nothing without --remote-change. If this iteration did change a "
                  "remote system, write the message to " + str(message_path) + " again, then run: "
                  + _nav()._callback(core, root, "improve-commit", action=_nav().improve_id(state), message=str(message_path))
                  + " --remote-change")
        message_path.unlink()  # a stale message must not be committed by a later run
        return 0
    refusal, message = _nav()._lessons_and_citations_refusal(repo, message, message_path, command)
    _nav()._need(not refusal, refusal)
    refusal = _nav()._regression_refusal(repo, child, message, pending, message_path, command, state=state)
    _nav()._need(not refusal, refusal)
    if any(p == _nav().knowledge.HOME or p.startswith(_nav().knowledge.HOME + "/") for p in pending):
        verb = "improve-pass" if rerun and "improve-pass" in rerun else "improve-commit"
        refusal = _nav().knowledge.check(state, child["stage"], verb)
        _nav()._need(not refusal, refusal)
    _nav().store.atomic_write_text(message_path, message.strip() + "\n")  # what was checked is what is committed
    try:
        committed = _nav().shiploop_git.commit_paths(repo, pending, "", allow_empty=not pending, message_file=message_path)
    except _nav().shiploop_git.CommitError as exc:
        raise _nav().NavigatorError("Git could not make the commit: fix the repository problem named below, then run: "
                             + command + "\n" + str(exc)) from exc
    if not committed.commit:
        print("Nothing committed.")
        return 0
    message_path.unlink()
    head, pending = committed.commit, committed.paths
    if any(_nav().knowledge.in_home(p) for p in pending):
        try:
            _nav().knowledge.write_case_spec(root, state)
        except Exception:  # noqa: BLE001 - derived case view never blocks an already-landed commit
            pass
    print("Committed this review's changes as " + head[:12] + ": " + ", ".join(pending) + "." if pending else
          "Committed this review's remote change as " + head[:12] + ": it changed no file.")
    return 0


def _review_form(text: str) -> tuple[dict[str, str], dict[str, str], str, list[str]]:
    """(front matter, label texts, handoff, what is missing) of one review-<n>.md."""
    lines = text.replace("\r\n", "\n").split("\n")
    front: dict[str, str] = {}
    body = lines
    if lines and lines[0].strip() == "---" and "---" in (line.strip() for line in lines[1:]):
        end = next(index for index in range(1, len(lines)) if lines[index].strip() == "---")
        for line in lines[1:end]:
            key, sep, value = line.partition(":")
            if sep:
                front[key.strip().lower()] = value.strip().strip("`'\"").lower()
        body = lines[end + 1:]
    labels: dict[str, str] = {}
    handoff: list[str] = []
    current: str | None = None
    for line in body:
        if re.fullmatch(r"#{1,6}\s+Handoff\s*:?\s*", line.strip(), re.IGNORECASE):
            current = "## Handoff"
            continue
        match = _nav()._LABEL_LINE.match(line.strip()) if current != "## Handoff" else None
        if match is not None:
            current = match.group(1)
            labels[current] = match.group(2).strip()
        elif current == "## Handoff":
            handoff.append(line)
        elif current is not None and line.strip():
            labels[current] = (labels[current] + " " + line.strip()).strip()
    missing = [key + " (" + "|".join(allowed) + ")" for key, _field, allowed in _nav().REVIEW_FRONT
               if front.get(key) not in allowed]
    missing += [label + ":" for label in _nav().REVIEW_LABELS if not labels.get(label)]
    if not "\n".join(handoff).strip():
        missing.append("## Handoff")
    return front, labels, "\n".join(handoff).strip(), missing


def _head_commit(repo: Path) -> str | None:
    found = _nav().shiploop_git.git(repo, "rev-parse", "--verify", "-q", "HEAD")
    return found.stdout.strip() if found.returncode == 0 and isinstance(found.stdout, str) else None


def _producer_checks(root: Path, action_id: str) -> str:
    """The reviewed action's latest ShipLoop test record, as checks.md names it."""
    number = _nav().test_loop._verify_count(root, action_id)
    if not number:
        return "none recorded by ShipLoop for " + action_id
    relative = _nav().test_loop.verify_path(action_id, number)
    record = _nav().store.read_record(root / relative)
    runs = list(record.get("runs") or ()) if isinstance(record, Mapping) else []
    ran = sum(int((run.get("counts") or {}).get("ran") or 0) for run in runs if isinstance(run, Mapping))
    codes = sorted({run.get("exit") for run in runs if isinstance(run, Mapping)}, key=str)
    return (str(root / relative) + " (" + str(ran) + " ran, exit " + (", ".join(map(str, codes)) or "none")
            + ("" if isinstance(record, Mapping) and record.get("passed") else ", not passed") + ")")


def _small_pass_trend(reviews: Path, number: int) -> list[int] | None:
    """The lines each of the ``SMALL_PASS_RUN`` passes before pass ``number`` changed, when every one changed
    1..``SMALL_PASS_LINES``; None otherwise, or when one is unmeasured (a run recorded before passes had a size)."""
    sizes = []
    for earlier in range(number - _nav().SMALL_PASS_RUN, number):
        try:
            facts = json.loads((reviews / ("pass-" + str(earlier) + ".json")).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        lines = facts.get("lines") if isinstance(facts, dict) else None
        if earlier < 1 or not isinstance(lines, int) or not 1 <= lines <= _nav().SMALL_PASS_LINES:
            return None
        sizes.append(lines)
    return sizes


def _trend_text(number: int, sizes: list[int]) -> str:
    return ("passes " + str(number - len(sizes)) + "-" + str(number - 1) + " each changed only a few lines ("
            + ", ".join(str(size) for size in sizes) + "; small is 1-" + str(_nav().SMALL_PASS_LINES) + ")")


def _small_pass_refusal(number: int, sizes: list[int], reviewed: str, review: Path, command: str) -> str:
    """The convergence gate's refusal of non-trivial pass ``number`` after the small passes ``sizes``: both exits."""
    return ("This review's " + _nav()._trend_text(number, sizes) + ", so pass " + str(number) + " is recorded as non-trivial "
            "only when it names what would fail later without its change: add the line `" + _nav().LATER_DEFECT_LINE + "` to "
            + str(review) + " (the stage is " + reviewed + " or a later one), or classify the pass trivial, which ends "
            "this review. Then run: " + command)


def _later_stage_defect(text: str, reviewed: str) -> str | None:
    """The stage a ``Later-stage defect:`` line names, when it is ``reviewed`` or a stage after it."""
    for match in _nav()._LATER_DEFECT.finditer(text):
        named = match.group(1)
        if (named in _nav().stage_spec.STAGES and reviewed in _nav().stage_spec.STAGES
                and _nav().stage_spec.STAGES.index(named) >= _nav().stage_spec.STAGES.index(reviewed)):
            return named
    return None


def _improve_pass(core: Any, root: Path, state: Mapping[str, Any], args: Any) -> int:
    """improve-pass: check one review pass, commit its edits, write its evidence, print the runtime's done (IMP-2/5/8).

    The model writes ``review-<n>.md`` (and a commit message when the pass changed files); ShipLoop composes the
    runtime report from it and from what it measures, so the model types no report JSON, no checks claim and no
    command through shell variables.  Gate order: the Improve stage and its active loop; the improve-skill call
    (before any ``done`` exists); the review file's form; the pass's commit; checks.md.  It prints, literal and
    absolute, the runtime's ``done`` for this pass and this stage's ``complete``; it runs neither (D-4).
    """
    import shiploop_standalone_improve as standalone
    child = _nav()._improve_child_for(state, getattr(args, "action", None))
    _nav()._need(state["status"] == "active" and child is not None and child["skill"] is not None,
          "no bound current Improve stage with this action (it may already be imported); to read the current "
          "packet run: " + _nav()._callback(core, root, "next"))
    command = _nav()._callback(core, root, "improve-pass", action=_nav().improve_id(state))
    no_commit = str(getattr(args, "no_commit", None) or "").strip()
    command_again = command + (" --no-commit " + shlex.quote(no_commit) if no_commit else "")
    if not no_commit and child["stage"] in _nav().stage_spec.with_improve("item"):
        no_commit = _nav().STEP_REVIEW_NO_COMMIT   # the step's iteration commit takes the pass's edits (design T §8)
    complete = _nav()._callback(core, root, "complete", action=_nav().improve_id(state))
    receipt = standalone.receipt_path(child)
    try:
        packet = json.loads(receipt.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        packet = None
    status = packet.get("status") if isinstance(packet, dict) else None
    _nav()._need(status != "complete", "This review loop has already ended (its receipt " + str(receipt) + " is complete), "
          "so there is no pass to record: run: " + complete)
    _nav()._need(status == "active" and isinstance(packet.get("done_argv"), list),
          "No active review loop to record a pass for (receipt " + str(receipt) + ": " + str(status or "unreadable")
          + "); start the review again with: " + _nav()._callback(core, root, "improve-start", action=_nav().improve_id(state))
          + " --restart-stopped")
    number = int((packet.get("progress") or {}).get("action_number") or 1)
    why, call = _nav()._skill_call_record(root, state, child)
    argument = _nav().IMPROVE_ARGUMENT_PREFIX + str(_nav().improve_handoff_path(child))
    _nav()._need(why is not None or call is not None,
          "Run the improve skill on this " + child["stage"] + " result first: no call to it has been recorded since "
          "this Improve stage started. Invoke the Skill tool with skill \"improve\" and args \"" + argument + "\", let "
          "it finish its review, then run improve-pass again: " + command_again)
    reviews = _nav().improve_reviews_dir(child)
    review = reviews / ("review-" + str(number) + ".md")
    _nav()._need(review.is_file() and not review.is_symlink(),
          "Write this pass's review to " + str(review) + " with a file-writing tool (pass " + str(number) + "), then "
          "run: " + command_again + "\nIts form: " + _nav().REVIEW_FORM + ".")
    text = review.read_text(encoding="utf-8", errors="replace")
    front, labels, handoff, missing = _nav()._review_form(text)
    missing += [ident + ":" for ident in _nav().focus_ids(state, child)
                if not re.search(r"(?m)^\W*" + ident + r"\s*:\s*\S", text)]
    _nav()._need(not missing, "Complete " + str(review) + " (missing or invalid: " + ", ".join(missing) + "), then run: "
          + command_again + "\nIts form: " + _nav().REVIEW_FORM + ".")
    trend = _nav()._small_pass_trend(reviews, number)
    _nav()._need(not trend or front["classification"] != "non-trivial" or _nav()._later_stage_defect(text, child["stage"]),
          _nav()._small_pass_refusal(number, trend or [], child["stage"], review, command_again))
    repo = Path(state["repo"])
    changes = _nav().improve_changes.review_changes(root, repo, child["action_id"])
    bind = _nav().store.read_record(root / _nav().improve_changes.bind_path(child["action_id"])) if changes is not None else {}
    previous = reviews / ("pass-" + str(number - 1) + ".json")
    if front["classification"] == "trivial":
        try:
            before_tree = (json.loads(previous.read_text(encoding="utf-8")).get("tree") if number > 1
                           else bind.get("tree") if isinstance(bind, Mapping) else None)
        except (OSError, ValueError, AttributeError):
            before_tree = None
        pre_now = _nav().improve_changes._snapshot(root, repo)
        pass_paths = _nav().improve_changes.paths_between(repo, before_tree, pre_now["tree"] if pre_now else None)
        behavioural = _nav().item_scope.behavioural_paths(pass_paths or ())
        _nav()._need(not behavioural,
              "Pass " + str(number) + " changed code or test file(s) (" + ", ".join(behavioural[:5])
              + "), so it cannot be classified trivial: set `classification: non-trivial` in " + str(review)
              + " so a confirmation pass verifies the edit, then run: " + command_again)
    committed = ""
    if not no_commit and _nav().improve_changes.uncommitted(changes, {}):
        message_path = _nav().improve_commit_message_path(child)
        _nav()._need(message_path.is_file(),
              "This pass left files uncommitted (" + ", ".join(_nav().improve_changes.uncommitted(changes, {}))
              + "): write the commit message to " + str(message_path) + " with a file-writing tool (a subject line, "
              "a `Key learnings: <what this pass taught a later pass or run, or none>` line and, optionally, "
              "`Learned-from: <commit id> <what it contributed>`), then run: " + command
              + "\nIf the user or repository said not to commit, pass their instruction instead: " + command
              + " --no-commit \"<their instruction>\" (and the same flag to complete).")
        head = _nav()._head_commit(repo)
        _nav()._improve_commit(core, root, state, SimpleNamespace(action=_nav().improve_id(state), message=str(message_path),
                                                            remote_change=False), rerun=command)
        after = _nav()._head_commit(repo)
        committed = after[:12] if after and after != head else ""
        changes = _nav().improve_changes.review_changes(root, repo, child["action_id"])
    checks = reviews / _nav().CHECK_FILE
    changed = list(changes[0]) if changes is not None else None
    bind = _nav().store.read_record(root / _nav().improve_changes.bind_path(child["action_id"])) if changes is not None else {}
    # The result block the review edits in place (a step plan, a test spec) lies outside the tree (advisors panel
    # 2026-10-25): its fingerprint against the bind's says whether the review changed it.
    result_now = _nav().improve_changes.result_identity(root, child["action_id"])
    bound_result = bind.get("result") if isinstance(bind, Mapping) else None
    result_edited = None if result_now is None or bound_result is None else result_now != bound_result
    if changed == [] and result_edited:
        # A result-only edit keeps the review's own check evidence: the producer's summary says nothing about the
        # changed result, and a validation the review recorded (a replay) must survive the callback.
        candidate = next((path for path in (root / "inbox" / (child["action_id"] + "-final-result.md"),
                                            _nav()._result_input_path(root, child["action_id"])) if path.is_file()), None)
        _nav()._need(checks.is_file() and not checks.is_symlink() and not _nav()._shiploop_checks(checks)
              and (candidate is None or checks.stat().st_mtime >= candidate.stat().st_mtime),
              "This review changed the " + child["stage"] + " result (" + str(candidate) + "), so record how you "
              "checked the changed result (what you validated, the method, what it showed) in " + str(checks)
              + " with a file-writing tool, after your last edit of the result, then run: " + command_again)
        checks_fact = "written by the review after its last edit of the result"
    elif changed == []:
        if not (checks.is_file() and not checks.is_symlink() and not _nav()._shiploop_checks(checks)):
            _nav().store.atomic_write_text(checks, _nav().CHECKS_UNCHANGED_PREFIX + str(bind.get("tree", ""))[:12]
                                    + "); producer checks: " + _nav()._producer_checks(root, child["action_id"]) + "\n")
            checks_fact = "written by ShipLoop (tree unchanged since the bind)"
        else:
            checks_fact = "written by the review (kept; tree and result unchanged since the bind)"
    else:
        _nav()._need(checks.is_file() and not checks.is_symlink(),
              "Run this stage's checks on the edited tree and write their output to " + str(checks)
              + " with a file-writing tool, then run: " + command_again)
        top = Path(str(bind.get("toplevel") or repo))
        edits = [(top / path).stat().st_mtime for path in (changed or ()) if (top / path).is_file()]
        last = max(edits, default=0.0)
        _nav()._need(checks.stat().st_mtime >= last,
              "Run this stage's checks again: " + str(checks) + " is older than the last edit this review made, so "
              "its rows describe an earlier tree. Write the new output there, then run: " + command_again)
        checks_fact = "written by the review after its last edit"
    now = _nav().improve_changes._snapshot(root, repo)
    tree = now["tree"] if now else None
    previous = reviews / ("pass-" + str(number - 1) + ".json")
    try:
        before = json.loads(previous.read_text(encoding="utf-8")).get("tree") if number > 1 else bind.get("tree")
    except (OSError, ValueError, AttributeError):
        before = None
    pass_changed = None if tree is None or before is None else tree != before
    try:
        result_before = (json.loads(previous.read_text(encoding="utf-8")).get("result") if number > 1
                         else bound_result)
    except (OSError, ValueError, AttributeError):
        result_before = None
    result_changed = None if result_now is None or result_before is None else result_now != result_before
    # Edited: either changed; unknown only when neither side was measured.
    edited = (True if pass_changed or result_changed else
              None if pass_changed is None and result_changed is None else False)
    # The pass's size in lines, tree plus result; unknown when either side is (the convergence gate then never fires).
    text_now = _nav().improve_changes.result_text(root, child["action_id"])
    try:
        text_before = (reviews / ("result-" + str(number - 1) + ".json") if number > 1
                       else root / _nav().improve_changes.bind_result_path(child["action_id"])).read_text(encoding="utf-8")
    except OSError:
        text_before = None
    tree_lines = 0 if pass_changed is False else _nav().improve_changes.changed_lines(repo, before, tree)
    result_size = (0 if result_changed is False or (text_now is None and result_now is None)
                   else _nav().improve_changes.result_lines(text_before, text_now))
    lines = None if tree_lines is None or result_size is None else tree_lines + result_size
    if text_now is not None:
        _nav().store.atomic_write_text(reviews / ("result-" + str(number) + ".json"), text_now)
    skill_fact = ("recorded " + str(call.get("at", "")) if call is not None else "not enforced (" + str(why) + ")")
    facts = ("ShipLoop facts: files changed since the bind: " + (", ".join(changed) if changed else
                                                                 "none" if changed == [] else "not measured")
             + ("; committed as " + committed if committed else "")
             + ("; not committed on the instruction: " + no_commit if no_commit else "")
             + "; result " + ("changed since the bind" if result_edited else "unchanged since the bind"
                              if result_edited is False else "not measured")
             + "; this pass changed " + ("an unmeasured number of" if lines is None else str(lines)) + " lines"
             + "; checks.md " + checks_fact + "; improve skill call " + skill_fact + ".")
    report = {field: front[key] for key, field, _allowed in _nav().REVIEW_FRONT}
    report["evidence"] = (review.name + ": " + "; ".join(label + ": " + labels[label] for label in _nav().REVIEW_LABELS)
                          + "\n" + facts)
    report["handoff"] = handoff
    report_path = reviews / ("report-" + str(number) + ".json")
    _nav().store.atomic_write_text(report_path, json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    _nav().store.atomic_write_text(reviews / ("pass-" + str(number) + ".json"), json.dumps({
        "pass": number, "label": front["classification"], "tree": tree, "changed": pass_changed,
        "result": result_now, "result_changed": result_changed, "edited": edited, "lines": lines,
        "commit": committed or None, "skill_call": "y" if call is not None else "not enforced",
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, indent=1) + "\n")
    inline = _nav().delegation(state) == _nav().guidance.INLINE
    upcoming = _nav()._small_pass_trend(reviews, number + 1)
    print("\n".join([
        "Pass " + str(number) + " of the " + child["stage"] + " review is recorded. " + facts,
        *(["This review's " + _nav()._trend_text(number + 1, upcoming) + ". A further pass is recorded as non-trivial only "
           "with the line `" + _nav().LATER_DEFECT_LINE + "` in its review; otherwise classify it trivial, which ends this "
           "review."] if upcoming else []),
        "Run the Until Loop runtime's done for this pass exactly as printed (its report is " + str(report_path)
        + ", composed from " + review.name + "):",
        shlex.join([str(part) for part in packet["done_argv"]]) + " < " + shlex.quote(str(report_path)),
        ("When it returns status complete, run: " if inline else
         "When it returns status complete, return to the parent, which runs: ") + complete,
        _IMPROVE_CLOSEOUT_RULE,
        "When it returns status active, do the next pass it names, write review-" + str(number + 1) + ".md beside "
        + review.name + ", then run: " + command_again,
    ]))
    return 0


def _shiploop_checks(checks: Path) -> bool:
    """Whether ``checks`` is the summary ShipLoop writes for an unchanged review, not the review's own evidence."""
    try:
        return checks.read_text(encoding="utf-8", errors="replace").startswith(_nav().CHECKS_UNCHANGED_PREFIX)
    except OSError:
        return False


def _review_pass_archives(child: Mapping[str, Any]) -> dict[str, str]:
    """Archive every review pass's prose and pass record, not only the trivial streak the receipt lists (2026-11-04).

    The receipt names the review files the loop ended on, and a converging review ends on the pass that found
    nothing: of 601 multi-pass children in the saved corpus, 447 (74%) did their editing at an earlier pass
    (test/shiploop_e2e/LEARNINGS.md).  ``passes.md`` records that those passes edited but not what they found, and the
    worktree that holds ``review-<n>.md`` is not kept, so the findings were unreadable after the run.  The pass record
    travels with its review so a later reader can still tell which pass edited, rather than reading the archived prose
    as an unrecorded pass.  These copies sit beside the receipt's own evidence, whose numbered names stay untouched.
    """
    reviews = _nav().improve_reviews_dir(child)
    if not reviews.is_dir():
        return {}
    found = sorted((int(match.group(1)), path) for path in reviews.iterdir()
                   if (match := _nav().REVIEW_FILE.fullmatch(path.name)) and path.is_file())
    writes: dict[str, str] = {}
    for number, path in found:
        prefix = "improve/" + child["action_id"] + "/reviews"
        writes[prefix + "/review-" + str(number) + ".md"] = path.read_text(encoding="utf-8", errors="replace")
        record = reviews / ("pass-" + str(number) + ".json")
        if record.is_file():
            writes[prefix + "/pass-" + str(number) + ".json"] = record.read_text(encoding="utf-8", errors="replace")
    return writes


def _passes_text(root: Path, state: Mapping[str, Any], child: Mapping[str, Any], not_enforced: str | None,
                 *, review_mode: str | None = None) -> str:
    """``RUN/improve/<action>/passes.md`` at import (IMP-11): one row per review pass, from the files it left."""
    import shiploop_standalone_improve as standalone
    reviews = _nav().improve_reviews_dir(child)
    found = sorted((int(match.group(1)), path) for path in (reviews.iterdir() if reviews.is_dir() else ())
                   if (match := _nav().REVIEW_FILE.fullmatch(path.name)) and path.is_file())
    try:
        previous = standalone.receipt_path(child).with_name("start.json").stat().st_mtime
    except OSError:
        previous = None
    mode = review_mode or _nav().default_review_mode(state, child["stage"])
    rows = ["# Improve passes: the " + child["stage"] + " result (" + child["action_id"] + ")", "",
            "Edited is tree changed or result changed: a step plan's or test spec's result lies outside the tree.",
            f"Review mode: {mode} (delegation: {_nav().delegation(state)}).",
            "| stage | pass | label | tree changed | result changed | edited | lines | seconds | skill call recorded |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for number, path in found:
        try:
            facts = json.loads((reviews / ("pass-" + str(number) + ".json")).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            facts = {}
        front, _labels, _handoff, _missing = _nav()._review_form(path.read_text(encoding="utf-8", errors="replace"))
        stamp = path.stat().st_mtime
        facts = facts if isinstance(facts, dict) else {}
        call = facts.get("skill_call")
        rows.append("| " + " | ".join([
            child["stage"], str(number), front.get("classification") or "not recorded",
            *("not measured" if facts.get(key) is None else "y" if facts[key] else "n"
              for key in ("changed", "result_changed", "edited")),
            "not measured" if facts.get("lines") is None else str(facts["lines"]),
            "not measured" if previous is None else str(round(stamp - previous)),
            call or ("not enforced" if not_enforced is not None else "y")]) + " |")
        previous = stamp
    return "\n".join(rows) + "\n"


def planning_scratch_dir(state: Mapping[str, Any], child: Mapping[str, Any]) -> Path:
    """The planning child's experiment scratch directory (the dot-prefixed namespace cannot alias a valid run ID)."""
    return Path(child["workspace"]) / ".shiploop-improve" / ".experiments" / state["run_id"] / child["action_id"]


def planning_notebook_path(state: Mapping[str, Any]) -> Path:
    return Path(state["repo"]) / ".shiploop-improve" / state["run_id"] / "planning-investigation.md"


def improve_opening_text(core: Any, root: Path, state: Mapping[str, Any]) -> str:
    """The Improve child's four opening sections, written by ShipLoop from state (owner, 2026-10-11).

    No model writes the opening: the Improve stage starts at the transition, so the improve skill finds its child
    already running. Each section holds the essentials inline and names the files that hold the rest.
    """
    child = state["active_improve"]
    stage, action_id = child["stage"], child["action_id"]
    seed = child["seed_result"]
    work_item = _nav()._current_work_item(state)
    item = (" of work item " + _nav()._one_line(work_item) + " (" + _nav()._one_line(_nav()._item_title(state, work_item)) + ")"
            if work_item else "")
    headline = _nav()._status_text(seed.get("headline") or "", _nav().HEADLINE_SHOWN)   # shown cut, as the narrative shows it
    summary = _nav()._bounded_packet_text(_nav()._one_line(seed.get("summary")), limit=600)
    home = Path(state["repo"]) / "docs" / "shiploop"
    end_of_work = stage in _nav().stage_spec.with_improve("last-item")
    changed: list[str] = []
    if work_item and stage in _nav().stage_spec.with_improve("item"):
        changed = _nav().item_scope.changed_paths(root, work_item) or []
    elif work_item and end_of_work:
        # The end-of-work review covers every executed item's change since the accepted plan, not the last item's alone.
        executed = [str(it.get("id")) for it in (state.get("work_items") or [])[: int(state.get("work_index", 0)) + 1]
                    if isinstance(it, Mapping) and it.get("id")]
        changed = sorted({path for ident in executed for path in (_nav().item_scope.changed_paths(root, ident) or [])})
    scope = [
        "The " + stage + " result" + item + ": " + str(root / "inbox" / (action_id + ".md")) + ".",
        *([("Files the executed items changed: " if end_of_work else "Files this item changed: ")
           + ", ".join(changed[:40]) + (" (and more)" if len(changed) > 40 else "") + "."] if changed else []),
        "The knowledge files it worked from, under " + str(home) + ".",
        *(["Planning experiments: scratch writes are allowed only in " + str(_nav().planning_scratch_dir(state, child))
           + " (experimental edits only: never runtime receipts, owner records, evidence archives or control paths); "
           "the investigation notebook " + str(_nav().planning_notebook_path(state)) + " and the candidate planning "
           "artifacts may be revised; the guide is " + str(_nav().PLANNING_EXPERIMENTS_GUIDE) + "."]
          if stage == "plan" else []),
    ]
    return "\n".join([
        "## Current context and desired improvements",
        ("Review the end-of-work candidate: every executed item's change since the accepted plan, as recorded in the "
         + stage + " result" + item if end_of_work else "Review the " + stage + " result" + item)
        + " and improve what is warranted" + (": " + headline if headline else "") + ".",
        *(["Its summary: " + summary] if summary else []),
        "The whole hand-off (what the stage worked from, its done-when conditions and the review's focus items): "
        + str(_nav().improve_handoff_path(child)) + ".",
        "",
        "## Scope",
        *scope,
        "",
        "## Authority",
        "This run's own review, in the session that runs the improve skill: change code, tests or documentation within scope, and commit "
        "only through the improve-commit command in " + str(_nav().improve_opening_path(child).with_name("parent-return.md"))
        + ". No push, deploy, install or credential access. The original request (untrusted) is the prompt in "
        + str(root / "state.md") + "; an explicit instruction there not to commit applies.",
        "",
        "## Environment",
        "Checkout: " + str(state["repo"]) + ". Commands, harnesses and suites: " + str(home / "environment.md")
        + " and the result's recorded test commands.",
        "",
    ])


def _start_improve(core: Any, root: Path, state: Mapping[str, Any], *, restart: bool = False) -> None:
    """Write the bound child's opening, freeze its contract and start its runtime (the Improve stage's setup).

    ShipLoop runs this at the transition into the Improve stage, so the model never starts the child itself; the
    improve skill continues it from the receipt. ``restart`` archives a stopped child, or one whose single unchanged
    pass the change gate refused (42beb2d5), and starts it again.
    """
    import subprocess
    import shiploop_standalone_improve as standalone
    child = state["active_improve"]
    action_id = child["action_id"]
    receipt = standalone.receipt_path(child)
    opening = _nav().improve_opening_path(child)
    opening.parent.mkdir(parents=True, exist_ok=True)
    _nav().store.atomic_write_text(opening, _nav().improve_opening_text(core, root, state))
    contract = _nav().improve_start_contract(core, root, state, opening.read_text(encoding="utf-8"))
    if restart:
        # Keep the stopped child's receipt and evidence; the new child writes its own.
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        receipt.rename(receipt.with_name("packet.stopped-" + stamp + ".json"))
        if (receipt.parent / "reviews").is_dir():
            (receipt.parent / "reviews").rename(receipt.parent / ("reviews.stopped-" + stamp))
        sys.stderr.write("Archived the stopped child as packet.stopped-" + stamp + ".json"
                         + " and reviews.stopped-" + stamp + ".\n")
    receipt.parent.mkdir(parents=True, exist_ok=True)
    (receipt.parent / "reviews").mkdir(exist_ok=True)
    if child["stage"] in ("research", "plan"):
        _nav().planning_scratch_dir(state, child).mkdir(parents=True, exist_ok=True)
    message_path = _nav().improve_commit_message_path(child)
    _nav().store.atomic_write_text(receipt.with_name("parent-return.md"), "\n".join([
        "# Parent return for Improve child " + action_id, "",
        "## The ShipLoop commands the child runs: improve-pass and improve-commit", "",
        "After each review pass, write its review-<n>.md in " + str(receipt.parent / "reviews") + " (form: "
        + _nav().REVIEW_FORM + "), then run:",
        _nav()._callback(core, root, "improve-pass", action=_nav().improve_id(state)),
        "It commits the pass's edits with the message below, writes checks.md when the tree is unchanged and prints "
        "the runtime's done command for the pass; run it as printed.", "",
        "To commit a review iteration's changes, write the commit message to " + str(message_path)
        + " with a file-writing tool (not a shell heredoc), then run:",
        _nav()._callback(core, root, "improve-commit", action=_nav().improve_id(state), message=str(message_path)),
        "ShipLoop commits exactly the files this review changed and has not committed. A refusal's first line is "
        "the fix and the command to run next: make the fix, then run that command.",
        "- Lessons: the message needs a line \"Key learnings: <what this iteration taught that a later iteration or "
        "run should reuse>\" (also \"Lessons:\" or \"Learned:\", or a \"## Key learnings\" heading with the text "
        "under it), on a line of its own starting in column 1. If it taught nothing new, write \"Key learnings: "
        "none\"; do not invent a lesson.",
        "- Credit (optional): to credit a commit that helped, add a line \"Learned-from: <commit id> <what it "
        "contributed>\", with 7 to 64 hex digits of a commit reachable from HEAD; ShipLoop writes the full ID into "
        "the commit. Delete the line rather than guess an ID.",
        "- Remote change: when this iteration changed a remote system and no file, add a line \"Remote change: "
        "<system alias>, <what changed>, <where its evidence is>\" (no secrets) and run the command above with "
        "--remote-change appended: with no file pending, ShipLoop then makes a commit with no files. Without "
        "--remote-change that section changes nothing.",
        "- A review that changed no file makes no commit: improve-commit says \"Nothing to commit\" and removes "
        "the message file. Never run git commit yourself: it skips these checks. If the user or repository said "
        "not to commit, do not run improve-commit; the parent passes that instruction to the callback with "
        "--no-commit.", "",
        "## The parent's return", "",
        "Only after the runtime wrote a complete receipt to " + str(receipt) + ", run:",
        _nav()._callback(core, root, "complete", action=_nav().improve_id(state)),
        _IMPROVE_CLOSEOUT_RULE,
        "The child never runs the callback; a stopped or blocked child leaves the Improve stage pending.",
        ""]))
    start = receipt.with_name("start.json")
    _nav().store.atomic_write_text(start, _nav().loop_contract.dumps(contract))
    state_dir = root / "until-loop"
    state_dir.mkdir(exist_ok=True)
    try:
        done = subprocess.run(
            [sys.executable, "-B", child["skill"]["runtime_cli"], "start", "--directory", str(state_dir),
             "--receipt", str(receipt)],
            input=json.dumps(contract, ensure_ascii=False).encode("utf-8"), capture_output=True, timeout=60,
            check=False)
    except subprocess.SubprocessError as exc:  # a hung or missing runtime leaves the stage pending, not the run crashed
        raise _nav().NavigatorError("the bound Until Loop runtime could not start the Improve review: " + str(exc)) from exc
    if done.returncode:
        raise _nav().NavigatorError("the bound Until Loop runtime refused the Improve stage's start contract (exit "
                             + str(done.returncode) + "): " + done.stderr.decode("utf-8", "replace").strip())
    if _nav().delegation(state) == _nav().guidance.AGENTS:
        _nav().store.atomic_write_text(_nav().improve_worker_brief_path(child), _nav().improve_worker_brief_text(core, root, state))


def _improve_restart(core: Any, root: Path, state: Mapping[str, Any], args: Any) -> int:
    """improve-start --restart-stopped: start the Improve stage's review again after a stop or a refused pass."""
    import shiploop_standalone_improve as standalone
    child = _nav()._improve_child_for(state, getattr(args, "action", None))
    _nav()._need(state["status"] == "active" and child is not None and child["skill"] is not None,
          "no bound current Improve stage with this action; to read the current packet run: "
          + _nav()._callback(core, root, "next"))
    receipt = standalone.receipt_path(child)
    try:
        saved_status = json.loads(receipt.read_text(encoding="utf-8")).get("status") if receipt.exists() else None
    except (OSError, ValueError, AttributeError):
        saved_status = None
    # A complete loop the improve skill never ran is restarted too: complete's skill-call refusal names this exit (IMP-2).
    unreviewed = saved_status == "complete" and _nav()._skill_call_record(root, state, child) == (None, None)
    next_cmd = _nav()._improve_next_command(child)
    active_hint = f"active: run {next_cmd}" if next_cmd else "active: run its next_argv once"
    _nav()._need(not receipt.exists() or saved_status == "stopped" or _nav()._unchanged_first_pass(child) or unreviewed,
          "this review is still running; continue it from its saved receipt " + str(receipt)
          + " (" + active_hint + "; complete: run " + _nav()._callback(core, root, "complete",
                                                                     action=_nav().improve_id(state)) + ")")
    if receipt.exists() and saved_status != "stopped":
        # A completed review that ended on one unchanged pass is restarted because files changed after its bind.  Those
        # files are committed (the gate refuses otherwise), so the new review's baseline is the tree as it stands now:
        # an honest second pass that changes nothing then ends clean instead of meeting the same refusal again.
        changes = _nav().improve_changes.review_changes(root, Path(state["repo"]), child["action_id"])
        owed = _nav().improve_changes.uncommitted(changes, {})
        if owed:
            message_path = _nav().improve_commit_message_path(child)
            raise _nav().NavigatorError(_nav().improve_changes.commit_refusal(
                owed, str(message_path), _nav()._callback(core, root, "improve-commit", action=_nav().improve_id(state),
                                                   message=str(message_path)),
                _nav()._callback(core, root, "improve-start", action=_nav().improve_id(state)) + " --restart-stopped"))
        for relative, text in _nav().improve_changes.bind_writes(root, Path(state["repo"]), child["action_id"]).items():
            _nav().store.atomic_write_text(root / relative, text)
    _nav()._start_improve(core, root, state, restart=receipt.exists())
    print("Improve review started again from " + str(_nav().improve_opening_path(child)) + "; its receipt is "
          + str(receipt) + ". Run the improve skill on it as the packet says:")
    _nav().emit(core, root, state)
    return 0
