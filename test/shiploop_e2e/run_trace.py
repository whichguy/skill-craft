#!/usr/bin/env python3
"""ShipLoop's run trace, read for the harness: the facts a run records about itself, where the host stream only hints.

Since shiploop 1.12.0 every run appends ``RUN/trace.jsonl`` (``skills/shiploop/scripts/shiploop_trace.py``): each command
that named the run, with its exit code and refusal text; each packet printed, with the copy kept as sent
(``packets/sent/<sha>.md``); each keepalive stop decision, with the text it put into the turn. This module reads it through
that script's own reader (``shiploop_trace.build``), so the harness and ``shiploop trace`` attribute events the same way, and
gives the harness's readers one shape:

- ``failures``: every traced command that exited non-zero, in order (a failed check included and flagged: ``shiploop check``, or ``complete --check-only`` before it; as the
  host stream counted them), with the stage the run was in, the action, the refusal text and its first line;
- ``completes``: non-check-only ``complete`` commands with their existing accepted bit and the accepted action/stage/item/outcome
  rows they recorded; ``complete_attempts`` also includes check-only, held (a trace saved before owner notes were
  accounted for by rows: an older engine held a callback once for a note) and crashed ``complete`` commands, for
  provenance checks that must reject any callback on a script-accepted action;
- ``packets``: per action, every print, with its text as sent, its size as printed and whether it repeated an earlier one;
- ``hooks``: every keepalive stop decision with its text, and every session end the host reported (``hook=session-end``);
- ``notes``: every owner note, where it stands (open, carried, settled) and its rows, as ``shiploop trace`` reads it.

``checks`` reads four live behaviours from them (keepalive text, packet copies, owner notes, session end) into
metrics.json.

The host stream stays the source of what the model did (its calls, text and turns); the trace is ShipLoop's account of what it
sent and refused. A run with no ``trace.jsonl`` (before 1.12.0) reads None and its readers keep their stream sources.

``covers`` says whether the trace holds every refusal of a command on the run: false when a step the model accepted was
accepted outside the trace (the run predates it, or began before an upgrade) or the trace reached its size cap. A step the
harness seeded (its result is synthetic) is not the model's, so a step slice's trace still covers it.

The trace records only navigator commands that loaded the run. A command that named no run (``workspace plan-return
--workspace-root W``, whose refusal reads ``ShipLoop workspace blocked:``) or failed on its own command line (argparse:
``shiploop complete: error: ...``) is in the host stream only, and so are the routed verbs (ROUTED_VERBS): shiploop 1.13.1
stopped tracing them, and 1.12.0 traced their exit without text. Their failures are read from the stream on every release,
so runs on either side of 1.13.1 count them with one instrument, and ``read`` leaves them out of ``failures``.
``metrics.outside_trace`` tells such a stream failure, and the readers add it to the trace's, marked with its source.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "skills/shiploop/scripts"))
import shiploop_keepalive  # noqa: E402
import shiploop_store as store  # noqa: E402
import shiploop_trace  # noqa: E402

FILE = shiploop_trace.TRACE_FILE
LINE_LIMIT = 200  # characters of a refusal's first line, as metrics.failure_line keeps a stream refusal's
NO_TEXT = "no refusal text recorded"
# What argparse prints when a ShipLoop command line does not parse (``usage: shiploop complete ...``, then
# ``shiploop complete: error: the following arguments are required: --action``): the run is never loaded, so never traced.
USAGE_ERROR = re.compile(r"^(?:usage: shiploop\b|shiploop(?: [\w-]+)?: error: )", re.M)
# Pre-trace sandbox grant refusals (`_grant_refusal` in shiploop_protocol.py exits 3 before `_TRACE["before"]` is set, so
# `trace.jsonl` never records them even on traced verbs such as `check`, `complete`, `improve-pass`, or `next`).
PRE_TRACE_GRANT_REFUSAL = re.compile(r"^SHIPLOOP-GRANT-NEEDED:", re.M)
RUN_DIR_FLAG = re.compile(r"--run(?:-dir)?(?=\s|=)")
# The verbs shiploop_protocol hands to their own modules before the navigator loads the run: not traced from 1.13.1, traced
# with an exit and no text in 1.12.0. The harness reads their failures from the host stream on every release.
ROUTED_VERBS = frozenset(("lint", "red-check", "backchain-check"))
# A session end that freed the run is followed by the next session's claim within this long; a claim after it is
# indistinguishable from the stale-claim path the hook exists to beat (shiploop_keepalive.OWNER_STALE_SECONDS).
CLAIM_WITHIN_SECONDS = shiploop_keepalive.OWNER_STALE_SECONDS // 2


def first_line(text: str | None, limit: int | None = LINE_LIMIT) -> str:
    """The first non-blank line of a refusal's text (``limit`` characters), or NO_TEXT for a command that recorded none."""
    line = next((row.strip() for row in str(text or "").splitlines() if row.strip()), NO_TEXT)
    return line if limit is None else line[:limit]


def _seeded(state: dict, action: str | None) -> bool:
    record = (state.get("accepted") or {}).get(action) or {}
    result = record.get("result", record) if isinstance(record, dict) else {}
    return str((result or {}).get("summary", "")).startswith("Synthetic")


def read(run_dir: Path | str | None) -> dict | None:
    """The trace of ``run_dir`` in the harness's shape; None when the run has none, ``{"error": ...}`` when it cannot be read."""
    if run_dir is None or not (Path(run_dir) / FILE).is_file():
        return None
    run = Path(run_dir)
    try:
        model = shiploop_trace.build(run)
        state = store.read_record(run / "state.md")
    except Exception as exc:  # noqa: BLE001 - a record, never a refusal: the reader falls back to the stream
        return {"error": f"{type(exc).__name__}: {' '.join(str(exc).split())[:300]}"}
    facts, events = model["run"], model["events"]
    failures, completes, complete_attempts, packets, hooks = [], [], [], {}, []
    for event in events:
        owner = event.get("action") or event.get("for_action")
        if event["kind"] == "command" and event.get("verb") == "complete":
            action = event.get("action") or (event.get("cursor") or [None])[0]
            complete_attempts.append({"i": event["i"], "action": action, "check_only": bool(event.get("check_only")),
                                      "held": bool(event.get("held")), "crashed": bool(event.get("crashed")),
                                      "exit": event.get("exit")})
            if not event.get("check_only"):
                accepted_steps = [{key: row.get(key) for key in ("action", "stage", "item", "outcome")}
                                  for row in event.get("accepted") or [] if isinstance(row, dict)]
                completes.append({"i": event["i"], "action": action, "accepted": event.get("exit") == 0,
                                  "accepted_steps": accepted_steps})
        # A callback held once for owner notes (in a trace an older engine wrote) refused nothing, and a command interrupted
        # or crashed before it answered (``crashed``) is not ShipLoop's answer: neither is a failure here.
        if (event["kind"] == "command" and event.get("exit") not in (0, None) and event.get("verb") not in ROUTED_VERBS
                and not event.get("held") and not event.get("crashed")):
            before = (event.get("stage") or [None])[0]
            text = shiploop_trace._screened(event["error"]) if isinstance(event.get("error"), str) else None
            failures.append({"i": event["i"], "ts": event.get("ts"), "at": event.get("at"), "verb": event.get("verb") or "unknown",
                             "exit": event.get("exit"),
                             "check_only": bool(event.get("check_only") or event.get("verb") == "check"),
                             "action": event.get("action") or (event.get("cursor") or [None])[0] or owner,
                             "stage": before, "text": text, "line": first_line(text)})
        elif event["kind"] == "packet" and owner:
            packets.setdefault(owner, []).append({key: event.get(key) for key in (
                "i", "ts", "at", "stage", "item", "reviewed", "rev", "chars", "printed", "whole", "sha", "file", "head_file",
                "repeat")})
        elif event["kind"] == "hook":
            hooks.append({"i": event["i"], "ts": event.get("ts"), "at": event.get("at"), "action": owner,
                          "decision": event.get("decision"), "why": event.get("why"), "host": event.get("host"),
                          "hook": event.get("hook"), "session": event.get("session"), "released": event.get("released"),
                          "reason": event.get("reason"),
                          "text": shiploop_trace._screened(event["text"]) if isinstance(event.get("text"), str) else None})
    # Steps the trace did not see are the reader's `accepted` events; the harness's seeded ones were never the model's.
    unseen = [event.get("action") for event in events if event["kind"] == "accepted"]
    missed = [action for action in unseen if not _seeded(state, action)]
    reason = None
    if facts.get("capped"):
        reason = "the trace reached its size cap and stopped growing"
    elif missed:
        reason = (f"{len(missed)} accepted step{'s' if len(missed) != 1 else ''} the model ran before the trace began "
                  f"(traced since {facts.get('traced_since')})")
    return {
        "file": FILE, "covers": reason is None, "partial": reason, "traced_since": facts.get("traced_since"),
        "untraced_steps": facts.get("untraced_steps"), "seeded_steps": len(unseen) - len(missed),
        "failures": failures, "completes": completes, "complete_attempts": complete_attempts,
        "packets": packets, "hooks": hooks, "counts": model["counts"],
        "run_dir": str(run), "status": facts.get("status"), "notes": model.get("notes") or [],
        "older_notes": _older_notes(state, events),
    }


def _older_notes(state: dict, events: list) -> str | None:
    """What shows that an engine from before rows (ShipLoop 2.6 and earlier, which delivered a note by print) wrote this
    run: its state's delivery record (``owner_notes``) or a held or delivered event in its trace; None when nothing does.
    The engine's own trace reader reads rows only, so such a run's notes are never graded by rows here."""
    if isinstance(state, dict) and "owner_notes" in state:
        return "a delivery record in its state (owner_notes)"
    if any(event.get("kind") == "command" and (event.get("held") or event.get("delivered")) for event in events):
        return "held or delivered events in its trace"
    return None


def covers(traced: dict | None) -> bool:
    """Whether ``traced`` (``read``'s value) holds every refusal of a navigator command that loaded the run
    (``metrics.outside_trace`` names the others)."""
    return bool(traced) and "error" not in traced and bool(traced.get("covers"))


def why_not(traced: dict | None) -> str:
    """Why a reader keeps its stream source for this run."""
    if traced is None:
        return f"the run has no {FILE} (ShipLoop before 1.12.0)"
    if "error" in traced:
        return f"{FILE} could not be read: {traced['error']}"
    return f"{FILE} does not cover the run: {traced.get('partial')}"


def metric_failure(row: dict) -> dict:
    """One failure as metrics.json's ``shiploop_failures`` lists it: verb, exit and first line; a failed check is flagged, and a
    failure only the host stream shows (``source`` events.jsonl, see ``metrics.outside_trace``) names that source."""
    return {"verb": row["verb"], "exit": row["exit"], "line": row["line"], **({"check_only": True} if row.get("check_only") else {}),
            **({"source": "events.jsonl"} if row.get("source") == "events.jsonl" else {})}


def sent_texts(run_dir: Path, traced: dict) -> dict[str, list[str]]:
    """{action: the distinct texts its packet was sent with, oldest first}; a reprint of the same text is not a new one."""
    texts: dict[str, list[str]] = {}
    for action, sends in traced["packets"].items():
        for send in sends:
            if send.get("repeat") or not send.get("file"):
                continue
            try:
                texts.setdefault(action, []).append((Path(run_dir) / send["file"]).read_bytes().decode("utf-8", errors="replace"))
            except OSError:
                continue
    return texts


def _check(verdict: str, evidence: str, lines: list | None = None) -> dict:
    return {"verdict": verdict, "evidence": evidence, "lines": lines or []}


def checks(traced: dict | None) -> dict | None:
    """Four live behaviours the trace's fixtures prove (docs/shiploop-run-trace-journal.md, 2026-10-28), each read from
    the trace as {verdict, evidence, lines}: ``pass``, ``fail``, ``open`` (a note the run had not settled when it
    stopped short of done), ``not exercised`` (the run never did the thing, which is not a pass) or, for the owner note
    of a run an engine from before rows wrote, ``not applicable`` (that engine delivered notes by print: no row can
    settle them, so this check never fails such a run).

    - ``keepalive_text``: every keepalive stop decision that continued a turn recorded the text it put into the turn;
    - ``packet_copies``: every printed packet names a kept copy (``packets/sent/<sha>.md``) whose text has that hash, the
      copy the Run Review page reads; reprints are counted (``lines``). Until 2026-10-28 this was ``packet_reprint`` and
      read identical reprints only, which a fresh session's ``next`` reprint never is;
    - ``owner_note``: every owner note was settled by a row (applied, already or declined); ``--owner-note-at`` writes one
      mid-step;
    - ``session_end``: the host's session-end hook freed the run and the next session took it at once (``session_end`` below);
      ``slice.py --host-ends-session`` makes a clear exercise it.
    """
    if traced is None or "error" in traced:
        return None
    def lines(rows: list[dict]) -> list:
        return [row.get("i") for row in rows]

    continued = [hook for hook in traced["hooks"] if hook.get("decision") == "continue"]
    silent = [hook for hook in continued if not (hook.get("text") or "").strip()]
    keepalive = (_check("not exercised", "no stop decision continued a turn") if not continued else
                 _check("fail", f"{len(silent)} of {len(continued)} continuations recorded no text", lines(silent)) if silent else
                 _check("pass", f"{len(continued)} continuation{'s' if len(continued) != 1 else ''} with text; first: "
                                f"{first_line(continued[0]['text'], 120)}", lines(continued)))
    sends = [send for rows in traced["packets"].values() for send in rows]
    repeats = [send for send in sends if send.get("repeat")]
    broken = []
    for send in sends:
        try:  # the bytes as kept: a text read would turn a sent "\r" into "\n" and miss the hash
            data = (Path(traced["run_dir"]) / str(send.get("file"))).read_bytes()
        except OSError:
            data = None
        if data is None or not send.get("sha") or hashlib.sha256(data).hexdigest()[:16] != send["sha"]:
            broken.append(send)
    copies = (_check("not exercised", "no packet was printed") if not sends else
              _check("fail", f"{len(broken)} of {len(sends)} prints name no kept copy with their hash", lines(broken))
              if broken else _check("pass", f"{len(sends)} print{'s' if len(sends) != 1 else ''} ({len(repeats)} "
                                            f"reprint{'s' if len(repeats) != 1 else ''}), each with its kept copy",
                                    lines(repeats)))
    notes = traced.get("notes") or []
    unsettled = [note for note in notes if note.get("state") != "settled"]

    def told_one(note: dict) -> str:
        last = (note.get("rows") or [None])[-1]
        return (f"{note['id']} {note.get('state')}"
                + (f" ({last.get('did')} at {last.get('where')} #{last.get('step')})" if last else "")
                + (f", for {note['owed_by']}" if note.get("owed_by") else ""))
    told = "; ".join(told_one(note) for note in notes)
    older = traced.get("older_notes")
    note = (_check("not exercised", "no owner note was written to the run") if not notes else
            _check("not applicable", f"an engine without rows wrote this run ({older}): it delivered owner notes by "
                                     f"print, so no row settles them; {told}") if older else
            _check("pass", told) if not unsettled else
            _check("fail" if traced.get("status") == "done" else "open", told))
    return {"keepalive_text": keepalive, "packet_copies": copies, "owner_note": note, "session_end": session_end(traced)}


def session_end(traced: dict) -> dict:
    """The ``session_end`` check: the host's session-end hook freed the run, and the next session took it at once.

    A session end the trace holds (``hook=session-end``) says ``released``: true when that session's claim was removed, false
    when the stop hook had freed it first (a normal exit) or another session owned the run. The next session's claim is its
    first stop decision after the release that continued the turn (only the owner's does); a decision that let the host stop
    is a session that did not get the run. Each released row has one of three fates:
    - claimed within CLAIM_WITHIN_SECONDS: the hook freed the run and the next session took it: ``pass``;
    - the next session's first stop decision refused or came later than that: ``fail``;
    - no other session's stop decision followed (the run ended, or the harness did): ``not exercised``, as when no session
      end freed a claim at all (``released: false`` is a normal exit's row, not a failure of the hook)."""
    hooks = traced["hooks"]
    ends = [hook for hook in hooks if hook.get("hook") == "session-end"]
    if not ends:
        return _check("not exercised", "no session end reached the run's trace")
    freed = [hook for hook in ends if hook.get("released")]
    if not freed:
        return _check("not exercised", f"{len(ends)} session end{'s' if len(ends) != 1 else ''} recorded, none freed a claim "
                                       "(released false: the stop hook had freed the run first, or the session owned nothing)",
                      [hook["i"] for hook in ends])
    # Older evidence may omit the hook tag. Its allow/continue decisions still count, but tagged telemetry never does.
    stops = [hook for hook in hooks if hook.get("hook") in ("stop", None)
             and hook.get("decision") in ("allow", "continue") and hook.get("session")
             and isinstance(hook.get("ts"), (int, float))]
    claimed, failed, unseen = [], [], []
    for end in freed:
        later = [hook for hook in stops if (hook["ts"], hook["i"]) > (end["ts"], end["i"])
                 and hook["session"] != end.get("session")]
        if not later:
            unseen.append(end)
            continue
        first = min(later, key=lambda hook: (hook["ts"], hook["i"]))
        gap = first["ts"] - end["ts"]
        if first.get("decision") == "continue" and gap <= CLAIM_WITHIN_SECONDS:
            claimed.append((end, first, gap))
        else:
            failed.append((end, first, gap))
    if failed:
        end, first, gap = failed[0]
        return _check("fail", f"after the release at line {end['i']} the next session's first stop decision (line {first['i']}, "
                              f"{round(gap)} s later) was {first.get('decision')}: {first_line(first.get('why'), 100)}",
                      [row["i"] for pair in failed for row in pair[:2]])
    if claimed:
        end, first, gap = claimed[0]
        return _check("pass", f"freed the run at line {end['i']} ({end.get('host')}, {end.get('reason') or 'no reason'}); the next "
                              f"session continued it {round(gap)} s later" + (f" ({len(claimed)} releases)" if len(claimed) > 1 else ""),
                      [row["i"] for pair in claimed for row in pair[:2]])
    return _check("not exercised", f"{len(freed)} session end{'s' if len(freed) != 1 else ''} freed the run, but no other "
                                   "session's stop decision followed", [end["i"] for end in unseen])


def checks_line(found: dict | None) -> str | None:
    """The run's printed line for ``checks``: each check's verdict, the evidence of any that is not ``not exercised``."""
    if not found:
        return None
    return "; ".join(f"{name.replace('_', ' ')} {row['verdict']}" + ("" if row["verdict"] == "not exercised" else
                                                                       f" ({row['evidence']})") for name, row in found.items())


def checks_failed(traced: dict) -> int:
    """The run's failed checks: ``shiploop check`` and, in a run before that verb, ``complete --check-only``
    (``shiploop_trace`` reads only the verb, so its own count misses the older rows this harness still reads)."""
    return sum(bool(failure["check_only"]) for failure in traced["failures"])


def summary(traced: dict | None, stream_failures: int | None = None) -> dict | None:
    """The record metrics.json keeps of the trace: what it counted, whether it covers the run, the stream's own count, and the
    live checks (``checks``)."""
    if traced is None:
        return None
    if "error" in traced:
        return {"file": FILE, "error": traced["error"]}
    counts = traced["counts"]
    refusals = [f for f in traced["failures"] if not f["check_only"]]
    notes = traced.get("notes") or []
    return {"file": FILE, "covers": traced["covers"], "partial": traced["partial"], "traced_since": traced["traced_since"],
            "untraced_steps": traced["untraced_steps"], "seeded_steps": traced["seeded_steps"],
            "commands": counts.get("commands"), "refusals": len(refusals), "checks_failed": checks_failed(traced),
            "crashed": counts.get("crashed"),
            "packets": counts.get("packets"), "reprints": counts.get("reprints"),
            "continuations": counts.get("continuations"), "stops": counts.get("stops"),
            "notes": {"written": len(notes), "settled": sum(n.get("state") == "settled" for n in notes),
                      "carried": sum(n.get("state") == "carried" for n in notes),
                      "open": sum(n.get("state") == "open" for n in notes)},
            "stream_failures": stream_failures, "checks": checks(traced)}


_VIEW_SERVE_SEGMENT = re.compile(r"(?:^|[;&|]\s*|\bpython3\b[^;\n]*\s)(?:[^\s'\"]*[/\\])?shiploop\s+view\b[^\n;|&]*\s--serve\b")


def startup_viewer_compliance(commands: list[str] | tuple[str, ...],
                              assistant_texts: list[str] | tuple[str, ...]) -> dict:
    """Audit whether an E2E run relayed startup viewer instructions without launching ``view --serve``.

    Separate from ``checks(traced)``: reads shell command strings and initial assistant messages.
    """
    fg_calls: list[str] = []
    bg_calls: list[str] = []
    for raw in commands or ():
        cmd = " ".join(str(raw).split())
        if not cmd:
            continue
        for seg in re.split(r"(?:&&|\|\||[;\n])", cmd):
            part = seg.strip()
            if not part or re.match(r"^(?:echo|printf|grep|rg|cat)\b", part):
                continue
            if _VIEW_SERVE_SEGMENT.search(part) and "--stop-server" not in part:
                if "--background" in part:
                    bg_calls.append(part)
                else:
                    fg_calls.append(part)
    sample_texts = [str(t) for t in (assistant_texts or ())[:3] if str(t).strip()]
    joined = "\n".join(sample_texts)
    relayed = bool(
        re.search(r"https?://[A-Za-z0-9.\[\]:-]+:\d+/(?:runs/[^\s)\]>]+/)?", joined)
        or (re.search(r"\bview\b", joined) and "--serve" in joined)
    )
    if fg_calls:
        return {
            "verdict": "fail",
            "relayed": relayed,
            "foreground_serve_calls": fg_calls,
            "background_serve_calls": bg_calls,
            "evidence": f"agent launched foreground view --serve ({fg_calls[0][:120]})",
        }
    if not sample_texts and not bg_calls:
        return {
            "verdict": "not exercised",
            "relayed": False,
            "foreground_serve_calls": [],
            "background_serve_calls": [],
            "evidence": "no startup assistant messages captured",
        }
    if not relayed:
        return {
            "verdict": "fail",
            "relayed": False,
            "foreground_serve_calls": [],
            "background_serve_calls": bg_calls,
            "evidence": "startup messages omitted both live Hub URLs and the recommended view --serve command",
        }
    note = f"; unsolicited --background call ({bg_calls[0][:100]})" if bg_calls else ""
    return {
        "verdict": "pass",
        "relayed": True,
        "foreground_serve_calls": [],
        "background_serve_calls": bg_calls,
        "evidence": f"relayed startup viewer instruction without foreground --serve{note}",
    }
