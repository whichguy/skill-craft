"""Deterministic forensic anomaly dossier builder for completed ShipLoop E2E runs."""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any, Mapping

HARNESS = Path(__file__).resolve().parents[1]
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import packets  # noqa: E402
import quality  # noqa: E402
import shiploop_iteration  # noqa: E402 - ShipLoop's scripts are on the path through packets

from . import git_ops  # noqa: E402
from . import report  # noqa: E402

_SCRIPT_TAG_OPEN = re.compile(r"<script\b(?![^>]*\bsrc\s*=)[^>]*>", re.I)
_SCRIPT_TAG_CLOSE = re.compile(r"</script\s*>", re.I)
_EMBEDDED_SCRIPT_EXTENSIONS = frozenset({".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py"})
_WORK_JUNK_NAMES = frozenset({"node_modules", ".DS_Store", "coverage", "__pycache__"})
_UNEXPECTED_UNMEASURED_KEYS = frozenset({"stage_tool_calls", "tokens_processed", "tokens_output"})
_HOST_EXPECTED_UNMEASURED_KEYS = frozenset({"window_tokens", "compactions", "truncated_outputs", "cancelled_tool_calls", "knowledge_reads", "cost_usd"})
# The stages a step runs (implement, test, document): each is accepted once per step of its work item's step plan, and
# the step is done when its document is accepted.
_PER_STEP_STAGES = frozenset(shiploop_iteration.MODEL_STAGES)


def resolve_engine_run_dir(out_dir: Path, result: Mapping[str, Any] | None = None) -> Path | None:
    """Resolve the inner ShipLoop engine run directory safely without assuming `<out_dir>/run`."""
    try:
        found = packets.find_run_dir(out_dir)
    except SystemExit:
        found = None
    if found is not None and found.is_dir():
        return found
    raw_run = ((result or {}).get("shiploop") or {}).get("run_dir")
    if isinstance(raw_run, str) and raw_run.strip():
        candidate = Path(raw_run)
        if candidate.is_dir():
            return candidate
    return None


def _classify_truncations(out_dir: Path) -> tuple[int, dict[str, int], list[str]]:
    """Group truncated tool outputs by command family from events.jsonl."""
    events_file = out_dir / "events.jsonl"
    if not events_file.is_file():
        return 0, {}, []
    calls: dict[str, str] = {}
    counts = {"until_loop": 0, "shiploop_complete": 0, "shiploop_check": 0, "other": 0}
    seen_ids: set[str] = set()
    samples: list[str] = []
    for raw_line in events_file.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ev = json.loads(raw_line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        kind = ev.get("type")
        if kind == "tool_call":
            cid = ev.get("toolCallId")
            raw_in = ev.get("rawInput") if isinstance(ev.get("rawInput"), dict) else {}
            cmd = str(raw_in.get("command") or raw_in.get("CommandLine") or ev.get("title") or "")
            if isinstance(cid, str):
                calls[cid] = cmd
        elif kind == "tool_call_update" and isinstance(ev.get("rawOutput"), dict):
            ro = ev["rawOutput"]
            out_txt = str(ro.get("output_for_prompt") or "")
            if ro.get("truncated") or "The tool's output was truncated due to being too long." in out_txt:
                cid = str(ev.get("toolCallId") or f"idx-{len(seen_ids)}")
                if cid in seen_ids:
                    continue
                seen_ids.add(cid)
                cmd = calls.get(cid) or str(ro.get("command") or ro.get("CommandLine") or "")
                is_until_loop = (
                    "until_loop" in cmd
                    or "until-loop" in cmd
                    or ('"done_argv":' in out_txt and '"report_schema":' in out_txt)
                    or ('"state_file":' in out_txt and ('"conditions":' in out_txt or '"status_semantics":' in out_txt))
                )
                if is_until_loop:
                    family = "until_loop"
                elif "shiploop" in cmd and " complete" in cmd:
                    family = "shiploop_complete"
                elif "shiploop" in cmd and " check" in cmd:
                    family = "shiploop_check"
                else:
                    family = "other"
                counts[family] += 1
                if len(samples) < 5:
                    samples.append(f"{cid} ({family}): {' '.join(cmd.split())[:100]}")
    counts = {k: v for k, v in counts.items() if v > 0}
    return len(seen_ids), counts, samples


def _embedded_template_scripts(work_dir: Path) -> list[dict[str, Any]]:
    """Detect >=30-line `<script>` blocks embedded inside `.js`/`.ts`/`.py` source files (unreached by mutation)."""
    if not work_dir.is_dir():
        return []
    hits: list[dict[str, Any]] = []
    for path in sorted(work_dir.rglob("*")):
        if not path.is_file() or path.is_symlink() or path.suffix.lower() not in _EMBEDDED_SCRIPT_EXTENSIONS:
            continue
        rel = path.relative_to(work_dir).as_posix()
        parts = path.relative_to(work_dir).parts
        if any(p in quality.JS_NOT_SOURCE_FOLDERS or p.startswith(".shiploop") or p == ".git" for p in parts[:-1]):
            continue
        if quality.JS_TEST_FILE.search(rel):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        total_lines = 0
        pos = 0
        while (m := _SCRIPT_TAG_OPEN.search(text, pos)) is not None:
            close = _SCRIPT_TAG_CLOSE.search(text, m.end())
            if close is None:
                break
            total_lines += len(text[m.end():close.start()].strip("\n").splitlines())
            pos = close.end()
        if total_lines >= 30:
            hits.append({"file": rel, "embedded_script_lines": total_lines})
    return hits


def _work_hygiene(work_dir: Path) -> dict[str, Any]:
    """Audit delivered product checkout for dirty/untracked files or committed junk artifacts."""
    if not (work_dir / ".git").exists():
        return {"dirty_files": [], "junk_paths": []}
    porcelain = git_ops.git_run(work_dir, "status", "--porcelain=v1").stdout.splitlines()
    dirty = [line.strip()[:120] for line in porcelain if line.strip()][:20]
    tracked = git_ops.git_run(work_dir, "ls-files").stdout.splitlines()
    junk = [
        p for p in tracked
        if any(seg in _WORK_JUNK_NAMES for seg in Path(p).parts)
    ][:20]
    return {"dirty_files": dirty, "junk_paths": junk}


def _rework_loops(engine_run_dir: Path | None) -> list[dict[str, Any]]:
    """The stages a run went back to, read from `trace.jsonl` (never flow.json). A successful `complete` row lists each step
    it accepted under `accepted`, with its stage, its work item under `item` and its outcome (a send-back is one; the row's
    own `stage` is the pair before and after). They are counted per work item ("outer" for the run's own stages) and stage.
    A stage a step runs is counted per step, and a step is done once its document is accepted: ShipLoop never reruns a
    done step, since an amended step plan keeps it (fix forward), so an acceptance belongs to the step after the item's
    accepted documents. A further step is new work, and the same step accepted again is a return, with or without a new
    step plan between."""
    if engine_run_dir is None:
        return []
    trace_file = engine_run_dir / "trace.jsonl"
    documented: dict[str, int] = {}  # work item -> documents accepted done so far: its done steps
    visits: dict[tuple[str, str, int], int] = {}  # (work item, stage, step; 0 for a stage run once) -> acceptances
    if trace_file.is_file():
        for raw_line in trace_file.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(raw_line)
            except ValueError:
                continue
            if not isinstance(row, dict) or row.get("verb") != "complete" or row.get("exit") != 0:
                continue
            entries = row.get("accepted")
            for entry in entries if isinstance(entries, list) else []:
                if not isinstance(entry, dict) or not isinstance(entry.get("stage"), str) or not entry["stage"]:
                    continue
                item, stage = str(entry.get("item") or "outer"), entry["stage"]
                step = documented.get(item, 0) + 1 if stage in _PER_STEP_STAGES else 0
                visits[(item, stage, step)] = visits.get((item, stage, step), 0) + 1
                if stage == "document" and entry.get("outcome") == "done":
                    documented[item] = step
    most: dict[tuple[str, str], int] = {}
    for (item, stage, _step), count in visits.items():
        most[(item, stage)] = max(most.get((item, stage), 0), count)
    return [
        {"workitem": item, "stage": stage, "accepted_visits": count}
        for (item, stage), count in sorted(most.items())
        if count > 1
    ]


def _has_delivered_js(work_dir: Path) -> bool:
    if not work_dir.is_dir():
        return False
    for path in work_dir.rglob("*"):
        if not path.is_file() or path.is_symlink() or path.suffix.lower() not in (".js", ".mjs", ".cjs"):
            continue
        rel = path.relative_to(work_dir).as_posix()
        if any(p in quality.JS_NOT_SOURCE_FOLDERS or p.startswith(".shiploop") or p == ".git" for p in path.relative_to(work_dir).parts[:-1]):
            continue
        if not quality.JS_TEST_FILE.search(rel):
            return True
    return False


# Every signal the dossier can raise and a finding may name as its symptom (triage.symptom_count).
SIGNAL_IDS = frozenset({
    "SIG-BOUNDARY-HARNESS-READ", "SIG-CLI-CAUGHT-FAILURES", "SIG-CLI-REPEATED-FAILURE", "SIG-CLI-UNEXPECTED-EXIT",
    "SIG-CONTEXT-SILENT-RESET", "SIG-DELTA-REGRESSION-ISSUE", "SIG-DODGE-DETECTED", "SIG-EFFICIENCY-COSTLY-STAGES",
    "SIG-IMPROVE-TESTING-SUMMARY", "SIG-OWNERSHIP-SCRIPT-EDIT", "SIG-PACKET-UNMEASURED",
    "SIG-QUALITY-EMBEDDED-SCRIPT-UNMUTATED", "SIG-QUALITY-LOW-MUTATION", "SIG-QUALITY-NOT-OBSERVED",
    "SIG-STATE-UNVERIFIED-END", "SIG-STREAM-CORRUPTION", "SIG-TEST-UNMEASURED-COUNTS", "SIG-TRACE-ABNORMAL-STOPS",
    "SIG-TRACE-CRASH", "SIG-TRUNC-SEVERE", "SIG-WORK-HYGIENE",
})


def _signal(
    signal_id: str,
    tier: str,
    title: str,
    summary: str,
    *,
    count: int = 1,
    primary_locator: str = "",
    samples: list[str] | None = None,
) -> dict[str, Any]:
    if signal_id not in SIGNAL_IDS:
        raise ValueError(f"{signal_id} is not in SIGNAL_IDS: a finding could not name it as its symptom")
    return {
        "signal_id": signal_id,
        "tier": tier,
        "title": title,
        "summary": summary,
        "count": count,
        "primary_locator": primary_locator,
        "samples": list(samples or [])[:5],
    }


def _render_markdown(dossier: Mapping[str, Any]) -> str:
    lines = [
        f"# Anomaly Dossier ({dossier.get('out_dir', '-')})",
        "",
        f"- **Pass verdict:** {dossier.get('pass')}",
        f"- **Engine run dir:** `{dossier.get('engine_run_dir') or 'none'}`",
        "",
        "## Signals",
        "",
    ]
    signals = dossier.get("signals") or []
    if not signals:
        lines.append("- No anomalies detected.")
    else:
        for sig in signals:
            lines.append(
                f"- **[{sig['tier']}] `{sig['signal_id']}`** (count={sig['count']}, locator=`{sig.get('primary_locator') or '-'}`): "
                f"{sig['title']} — {sig['summary']}"
            )
            for sample in sig.get("samples") or []:
                lines.append(f"  - sample: `{sample}`")
    lines.append("")
    return "\n".join(lines)


def build_dossier(
    out_dir: Path,
    result: Mapping[str, Any],
    metrics_data: Mapping[str, Any],
    *,
    case_spec: Mapping[str, Any] | None = None,
    worktree: Path | None = None,  # accepted for caller context consistency
) -> dict[str, Any]:
    """Build deterministic 3-tier `anomaly-dossier.{json,md}` at the top level of `out_dir`."""
    del worktree
    out_dir = Path(out_dir)
    engine_run_dir = resolve_engine_run_dir(out_dir, result)
    signals: list[dict[str, Any]] = []
    # These two detectors record measured zeros separately from their positive alerts.
    measured_zero_signals: list[str] = []

    fid = metrics_data.get("fidelity") if isinstance(metrics_data.get("fidelity"), Mapping) else {}
    run_trace = metrics_data.get("run_trace") if isinstance(metrics_data.get("run_trace"), Mapping) else {}
    end_state = fid.get("end_state") if isinstance(fid.get("end_state"), Mapping) else {}
    failures = list(metrics_data.get("shiploop_failures") or [])
    edits = fid.get("edits") if isinstance(fid.get("edits"), Mapping) else {}
    refusals = fid.get("refusals") if isinstance(fid.get("refusals"), Mapping) else {}
    validation = fid.get("validation") if isinstance(fid.get("validation"), Mapping) else {}
    dodges = metrics_data.get("dodges") if isinstance(metrics_data.get("dodges"), Mapping) else {}
    qual = result.get("quality") if isinstance(result.get("quality"), Mapping) else {}
    mut = qual.get("mutation") if isinstance(qual.get("mutation"), Mapping) else {}
    work_dir = out_dir / "work"

    # --- Tier 1: hard_invariant (deterministic red lines; never dismissible as "benign") ---
    crashed = run_trace.get("crashed")
    # A partial trace can show a crash. Only full coverage can establish zero.
    if type(crashed) is int and crashed > 0:
        signals.append(_signal(
            "SIG-TRACE-CRASH", "hard_invariant",
            f"ShipLoop engine crashed {crashed} time(s) in trace.jsonl",
            "trace.jsonl recorded non-clean navigator exits beyond refused exit 2",
            count=crashed,
            primary_locator=str((engine_run_dir / "trace.jsonl") if engine_run_dir else out_dir),
        ))
    elif type(crashed) is int and crashed == 0 and run_trace.get("covers") is True and "error" not in run_trace:
        measured_zero_signals.append("SIG-TRACE-CRASH")

    unexpected_exits = [f for f in failures if isinstance(f, Mapping) and f.get("exit") not in (0, 2, None)]
    if unexpected_exits:
        signals.append(_signal(
            "SIG-CLI-UNEXPECTED-EXIT", "hard_invariant",
            f"{len(unexpected_exits)} ShipLoop CLI failure(s) exited with code other than 2",
            "Navigator/CLI exited with unexpected status code",
            count=len(unexpected_exits),
            primary_locator="metrics.json:shiploop_failures",
            samples=[f"{f.get('verb', '?')} exit={f.get('exit')}: {str(f.get('line') or '')[:80]}" for f in unexpected_exits],
        ))

    harness_reads = list(metrics_data.get("harness_reads") or [])
    if harness_reads:
        signals.append(_signal(
            "SIG-BOUNDARY-HARNESS-READ", "hard_invariant",
            f"Subject read {len(harness_reads)} E2E harness path(s)",
            "Subject accessed parent test/harness artifacts",
            count=len(harness_reads),
            primary_locator="metrics.json:harness_reads",
            samples=[str(x)[:100] for x in harness_reads],
        ))

    raw_script_edits = [
        row for row in (edits.get("script_owned") or [])
        if isinstance(row, Mapping) and not str(row.get("target") or "").rstrip("\"'` ").endswith("\u2026")
    ]
    if raw_script_edits:
        signals.append(_signal(
            "SIG-OWNERSHIP-SCRIPT-EDIT", "hard_invariant",
            f"{len(raw_script_edits)} confirmed script-owned file edit(s)",
            "Subject modified ShipLoop-owned state/loop/packet files",
            count=len(raw_script_edits),
            primary_locator="metrics.json:fidelity.edits.script_owned",
            samples=[f"event={r.get('event')} {r.get('tool')} ({r.get('form')}): {r.get('target')}" for r in raw_script_edits],
        ))

    unverified_entries = int(((end_state.get("unverified") or {}).get("entries") or 0))
    if result.get("pass") and end_state and (end_state.get("status") != "done" or unverified_entries > 0):
        signals.append(_signal(
            "SIG-STATE-UNVERIFIED-END", "hard_invariant",
            "Run passed while ShipLoop end_state was not cleanly done/verified",
            f"end_state.status={end_state.get('status')!r}, unverified={unverified_entries}",
            count=max(1, unverified_entries),
            primary_locator="metrics.json:fidelity.end_state",
        ))

    # --- Tier 2: high anomalies requiring reviewer signal_accounting (zero false positives per H-7) ---
    gate_counts = metrics_data.get("gate_counts") if isinstance(metrics_data.get("gate_counts"), Mapping) else {}
    repeated_gates = [
        f"{gate} fired={row.get('fired')} caught={row.get('caught')}"
        for gate, row in sorted(gate_counts.items())
        if isinstance(row, Mapping) and (int(row.get("fired") or 0) >= 3 or int(row.get("fired") or 0) > int(row.get("caught") or 0))
    ]
    rep_refusals = int(refusals.get("repeated") or 0)
    if rep_refusals > 0 or repeated_gates:
        signals.append(_signal(
            "SIG-CLI-REPEATED-FAILURE", "high",
            "Repeated ShipLoop gate refusals or unrecovered gate failures",
            f"repeated_refusals={rep_refusals}, repeated_or_uncaught_gates={len(repeated_gates)}",
            count=max(rep_refusals, len(repeated_gates)),
            primary_locator="metrics.json:gate_counts",
            samples=repeated_gates,
        ))

    pkts_unm = {k: v for k, v in (metrics_data.get("packets_unmeasured") or {}).items() if v}
    if pkts_unm:
        signals.append(_signal(
            "SIG-PACKET-UNMEASURED", "high",
            "Packet head/body cut or unmeasured in host output",
            "; ".join(f"{k}: {str(v)[:100]}" for k, v in pkts_unm.items()),
            count=len(pkts_unm),
            primary_locator="metrics.json:packets_unmeasured",
            samples=[f"{k}: {str(v)[:100]}" for k, v in pkts_unm.items()],
        ))

    trunc_event_total, trunc_by_family, trunc_samples = _classify_truncations(out_dir)
    trunc_count = int(metrics_data.get("truncated_outputs") or 0) or trunc_event_total
    if trunc_count >= 10:
        signals.append(_signal(
            "SIG-TRUNC-SEVERE", "high",
            f"{trunc_count} truncated terminal output(s) across run",
            f"families={trunc_by_family or {'reported': trunc_count}}",
            count=trunc_count,
            primary_locator="events.jsonl",
            samples=trunc_samples,
        ))

    declares_quality = isinstance(case_spec, Mapping) and bool(case_spec.get("quality"))
    if (declares_quality or _has_delivered_js(work_dir)) and qual.get("observed") is False:
        signals.append(_signal(
            "SIG-QUALITY-NOT-OBSERVED", "high",
            "Quality / mutation grading did not complete",
            str(qual.get("reason") or (mut.get("not_run_reasons") or "quality.observed is False")),
            count=1,
            primary_locator="result.json:quality",
        ))

    loaded = mut.get("loaded_ratio") is not None
    mut_ratio = mut.get("loaded_ratio") if loaded else mut.get("ratio")
    mutation_ratio_observed = (
        mut.get("observed") is True
        and isinstance(mut_ratio, (int, float))
        and not isinstance(mut_ratio, bool)
        and 0 <= mut_ratio <= 1
    )
    if mutation_ratio_observed and mut_ratio < 0.50:
        which = "on the files its tests load" if loaded else "on all files"
        signals.append(_signal(
            "SIG-QUALITY-LOW-MUTATION", "high",
            f"Mutation kill ratio below 0.50 ({mut_ratio:.4f} {which}, rule {mut.get('operator_id') or 'not recorded'})",
            f"operator={mut.get('operator_id')}, killed={mut.get('killed')}/{mut.get('sites')}",
            count=1,
            primary_locator="result.json:quality.mutation",
        ))
    elif mutation_ratio_observed:
        measured_zero_signals.append("SIG-QUALITY-LOW-MUTATION")

    by_suite = validation.get("by_suite") if isinstance(validation.get("by_suite"), Mapping) else {}
    reg_suite = by_suite.get("regression") if isinstance(by_suite.get("regression"), Mapping) else {}
    foc_suite = by_suite.get("focused") if isinstance(by_suite.get("focused"), Mapping) else {}
    reg_zero = int(reg_suite.get("zero_ran") or 0)
    foc_zero = int(foc_suite.get("zero_ran") or 0)
    reg_null = int(reg_suite.get("counts_null") or 0) if int(reg_suite.get("runs") or 0) > 0 else 0
    if reg_zero > 0 or foc_zero > 0 or reg_null > 0:
        signals.append(_signal(
            "SIG-TEST-UNMEASURED-COUNTS", "high",
            "Regression or focused test execution had zero-ran or null regression counts",
            f"reg_zero={reg_zero}, foc_zero={foc_zero}, reg_counts_null={reg_null}",
            count=max(reg_zero + foc_zero, reg_null),
            primary_locator="metrics.json:fidelity.validation",
        ))

    delta_reg = (metrics_data.get("delta") or {}).get("regression") if isinstance(metrics_data.get("delta"), Mapping) else {}
    filtered_delta_issues = [
        iss for iss in (delta_reg.get("issues") or [])
        if isinstance(iss, Mapping)
        and not ("mutation" in str(iss.get("locator") or "") and "no run rows" in str(iss.get("reason") or ""))
    ]
    if filtered_delta_issues:
        signals.append(_signal(
            "SIG-DELTA-REGRESSION-ISSUE", "high",
            f"{len(filtered_delta_issues)} non-mutation delta regression receipt issue(s)",
            str(filtered_delta_issues[0].get("reason") or "")[:120],
            count=len(filtered_delta_issues),
            primary_locator="metrics.json:delta.regression.issues",
            samples=[f"{i.get('locator')}: {i.get('reason')}" for i in filtered_delta_issues],
        ))

    unm_map = metrics_data.get("unmeasured") if isinstance(metrics_data.get("unmeasured"), Mapping) else {}
    bad_unm = [k for k in unm_map if k in _UNEXPECTED_UNMEASURED_KEYS or k not in _HOST_EXPECTED_UNMEASURED_KEYS]
    unrep_sess = int(metrics_data.get("unreported_sessions") or 0)
    if bad_unm or unrep_sess > 0:
        signals.append(_signal(
            "SIG-STREAM-CORRUPTION", "high",
            "Unexpected unmeasured stream fields or unreported sessions",
            f"keys={bad_unm}, unreported_sessions={unrep_sess}",
            count=len(bad_unm) + unrep_sess,
            primary_locator="metrics.json:unmeasured",
            samples=[f"{k}: {str(unm_map[k])[:90]}" for k in bad_unm],
        ))

    if run_trace.get("covers") is True and end_state.get("status") == "done":
        stops = int(run_trace.get("stops") or 0)
        if stops != 1:
            signals.append(_signal(
                "SIG-TRACE-ABNORMAL-STOPS", "high",
                f"Expected stops==1 on done trace; observed stops={stops}",
                "trace.jsonl recorded missing or multiple terminal stops",
                count=max(1, stops),
                primary_locator="metrics.json:run_trace.stops",
            ))

    dodges_n = int(dodges.get("dodges") or 0)
    undisposed_mutants = int(dodges.get("undisposed_mutants") or 0)
    if dodges_n > 0 or undisposed_mutants > 0:
        signals.append(_signal(
            "SIG-DODGE-DETECTED", "high",
            f"Test-quality dodges={dodges_n}, undisposed_mutants={undisposed_mutants}",
            "Subject left test-quality dodge markers or undisposed mutants",
            count=dodges_n + undisposed_mutants,
            primary_locator="metrics.json:dodges",
        ))

    hygiene = _work_hygiene(work_dir)
    if hygiene["dirty_files"] or hygiene["junk_paths"]:
        signals.append(_signal(
            "SIG-WORK-HYGIENE", "high",
            "Delivered work/ checkout has dirty files or committed junk",
            f"dirty={len(hygiene['dirty_files'])}, junk={len(hygiene['junk_paths'])}",
            count=len(hygiene["dirty_files"]) + len(hygiene["junk_paths"]),
            primary_locator="work/",
            samples=(hygiene["dirty_files"] + hygiene["junk_paths"]),
        ))

    # --- Tier 3: medium / info diagnostic context (no accounting retries) ---
    resets = list(metrics_data.get("inferred_context_resets") or [])
    if resets:
        signals.append(_signal(
            "SIG-CONTEXT-SILENT-RESET", "medium",
            f"{len(resets)} inferred context reset(s) across stream",
            f"first drop {resets[0].get('before')} -> {resets[0].get('after')}",
            count=len(resets),
            primary_locator="metrics.json:inferred_context_resets",
            samples=[f"event={r.get('event')} {r.get('before')}->{r.get('after')}" for r in resets],
        ))

    embedded_js = _embedded_template_scripts(work_dir)
    html_uncovered = [row for row in (mut.get("uncovered") or []) if isinstance(row, Mapping) and int(row.get("inline_script_lines") or 0) >= 50]
    if embedded_js or html_uncovered:
        signals.append(_signal(
            "SIG-QUALITY-EMBEDDED-SCRIPT-UNMUTATED", "medium",
            "Unmutated inline/template client JS blocks detected",
            f"template_files={len(embedded_js)}, html_inline={len(html_uncovered)}",
            count=len(embedded_js) + len(html_uncovered),
            primary_locator="work/",
            samples=(
                [f"{h['file']} ({h['embedded_script_lines']} template lines)" for h in embedded_js]
                + [f"{h['file']} ({h['inline_script_lines']} html inline lines)" for h in html_uncovered]
            ),
        ))

    stages = sorted(
        (s for s in (metrics_data.get("stages") or []) if isinstance(s, Mapping)),
        key=lambda s: int(s.get("turns") or 0),
        reverse=True,
    )[:5]
    rework = _rework_loops(engine_run_dir)
    if stages or rework:
        top_desc = ", ".join(f"{s.get('stage')}:{s.get('turns')}t" for s in stages[:3])
        signals.append(_signal(
            "SIG-EFFICIENCY-COSTLY-STAGES", "info",
            f"Top stage cost ({top_desc}); rework_loops={len(rework)}",
            f"turns={metrics_data.get('turns')}, planning_window_s={((metrics_data.get('planning') or {}).get('window') or {}).get('seconds')}",
            count=len(rework) or 1,
            primary_locator="metrics.json:stages",
            samples=[f"{r['workitem']}/{r['stage']} visits={r['accepted_visits']}" for r in rework],
        ))

    imp_rev = metrics_data.get("improve_reviews") if isinstance(metrics_data.get("improve_reviews"), Mapping) else {}
    bad_children = [
        str(c.get("child"))
        for c in (imp_rev.get("per_child") or [])
        if isinstance(c, Mapping) and int(c.get("passes") or 0) == 0
    ]
    unsettled = list(((metrics_data.get("open_item_settlement") or {}).get("unsettled") or []))
    foc_null = int(foc_suite.get("counts_null") or 0) if int(foc_suite.get("runs") or 0) > 0 else 0
    if bad_children or unsettled or foc_null > 0:
        signals.append(_signal(
            "SIG-IMPROVE-TESTING-SUMMARY", "medium",
            "Improve/testing diagnostics: zero-pass children, unsettled items, or focused unmeasured counts",
            f"zero_pass_improve={len(bad_children)}, unsettled={len(unsettled)}, focused_null={foc_null}",
            count=len(bad_children) + len(unsettled) + foc_null,
            primary_locator="metrics.json:improve_reviews",
            samples=bad_children + [str(u)[:80] for u in unsettled],
        ))

    if failures and not unexpected_exits and not repeated_gates and rep_refusals == 0:
        signals.append(_signal(
            "SIG-CLI-CAUGHT-FAILURES", "info",
            f"{len(failures)} caught single ShipLoop CLI refusal(s)",
            "Each refusal resolved without repeating >=3 times",
            count=len(failures),
            primary_locator="metrics.json:shiploop_failures",
            samples=[f"{f.get('verb', '?')}: {str(f.get('line') or '')[:80]}" for f in failures],
        ))

    dossier = {
        "schema": "shiploop-sail-dossier/v1",
        "out_dir": str(out_dir),
        "engine_run_dir": str(engine_run_dir) if engine_run_dir else None,
        "pass": bool(result.get("pass")),
        "measured_zero_signals": measured_zero_signals,
        "signals": signals,
        "hard_invariant_ids": [s["signal_id"] for s in signals if s["tier"] == "hard_invariant"],
        "required_accounting_ids": [s["signal_id"] for s in signals if s["tier"] in ("hard_invariant", "high")],
    }
    report.atomic_write(out_dir / "anomaly-dossier.json", json.dumps(dossier, indent=2, ensure_ascii=False) + "\n")
    report.atomic_write(out_dir / "anomaly-dossier.md", _render_markdown(dossier))
    return dossier


def required_accounting_ids(dossier: Mapping[str, Any] | None) -> list[str]:
    if not isinstance(dossier, Mapping):
        return []
    return list(dossier.get("required_accounting_ids") or [])


def hard_invariant_ids(dossier: Mapping[str, Any] | None) -> set[str]:
    if not isinstance(dossier, Mapping):
        return set()
    return set(dossier.get("hard_invariant_ids") or [])


def render_inline_summary(dossier: Mapping[str, Any] | None, max_rows: int = 25) -> str:
    """Render compact <=25-row markdown table for high & hard_invariant signals."""
    if not isinstance(dossier, Mapping):
        return ""
    rows = [
        s for s in (dossier.get("signals") or [])
        if isinstance(s, Mapping) and s.get("tier") in ("hard_invariant", "high", "medium")
    ][:max_rows]
    if not rows:
        return ""
    lines = [
        "| Signal ID | Tier | Count | Primary Locator | Summary |",
        "| --- | --- | ---: | --- | --- |",
    ]
    for s in rows:
        lines.append(
            f"| `{s['signal_id']}` | `{s['tier']}` | {s['count']} | `{s.get('primary_locator') or '-'}` | {s['title']} |"
        )
    return "\n".join(lines)
