"""Live status banners, atomic state persistence, and scrubbed HTML/Markdown voyage reports."""
from __future__ import annotations

import html
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any, Mapping

HARNESS = Path(__file__).resolve().parents[1]
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import run as runner  # noqa: E402


def atomic_write(path: Path, text: str) -> None:
    """Write ``text`` atomically via a same-directory temp file, fsync, and os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(path))
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def emit_banner(phase: str, detail: str = "", *, stream=None) -> None:
    target = sys.stdout if stream is None else stream
    msg = f"[sail] {phase}" + (f": {detail}" if detail else "")
    target.write(msg + "\n")
    target.flush()


ROLE_LABELS = (("subject", "Subject"), ("reviewer", "Reviewer"), ("judge", "Judge"), ("improver", "Improver and repair"))


def role_rows(state: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    """The host, model and effort each role of the voyage runs on, as its state records them."""
    roles = state.get("roles") if isinstance(state.get("roles"), Mapping) else {}
    return [(label, roles[key]) for key, label in ROLE_LABELS if isinstance(roles.get(key), Mapping)]


def fix_attempts(fix: Mapping[str, Any] | None) -> str:
    """How a fix got through verification, e.g. "needed a repair, 2 verifications"; "" if its record has none."""
    verifications = (fix or {}).get("verifications") or []
    if not verifications:
        return ""
    line = f"{len(verifications)} verification{'' if len(verifications) == 1 else 's'}"
    if any(session.get("role") == "repair" for session in (fix or {}).get("sessions") or []):
        line = f"needed a repair, {line}"
    rerun = [r.get("step") for v in verifications for r in v.get("reruns") or [] if r.get("pass")]
    if rerun:
        line += f", {', '.join(str(step) for step in rerun)} passed when run again"
    return line


def symptom_pairs(attempt: Mapping[str, Any]) -> list[str]:
    """Each fixed finding's symptom count before the fix and on the next run of its case, with the result, e.g.
    "D-A: 2 -> 0, gone", with a reason when the count is unavailable. "D-A: 2 -> not yet counted" until that run
    is assessed. Empty for a fix that was not kept."""
    fix = attempt.get("fix") or {}
    if fix.get("symptoms") is not None:
        lines = []
        for measurement in fix["symptoms"]:
            line = (f"{measurement.get('finding')}: {_count(measurement.get('before'))} -> "
                    f"{_count(measurement.get('after'))}, {measurement.get('result')}")
            if measurement.get("after") is None and measurement.get("reason"):
                line += f" ({measurement['reason']})"
            lines.append(line)
        return lines
    if fix.get("status") not in ("applied", "resolved_by_sync"):
        return []
    return [f"{f.get('id')}: {_count(f.get('symptom_count'))} -> not yet counted"
            for f in (attempt.get("triage") or {}).get("non_trivial") or []]


def _count(value: Any) -> str:
    return "-" if value is None else str(value)


def ratio_with_rule(ratio: Any, rule: Any) -> str:
    """A mutation ratio with the scoring rule it was counted under beside it, e.g. "0.8313 (js-3)"."""
    if not isinstance(ratio, (int, float)):
        return "-"
    return f"{ratio:.4f} ({rule})" if rule else f"{ratio:.4f}"


def _recorded_notes(triage: Mapping[str, Any]) -> list[str]:
    """The findings a run recorded that start no fix: minor ones, and material ones with no count."""
    return ([f"minor, recorded: {m.get('title')}" for m in triage.get("deferred_minor") or []]
            + [f"material, recorded with no count ({u.get('reason')}): {u.get('title')}" for u in triage.get("uncounted") or []])


def render_voyage_markdown(state: Mapping[str, Any]) -> str:
    lines = [
        f"# ShipLoop Sea-Trial Voyage ({state.get('campaign_id', 'unknown')})",
        "",
        f"- **Status:** {state.get('status', 'running')}",
        f"- **Plan:** {state.get('source_label', '-')}",
        f"- **Source mode:** {state.get('source_mode', '-')}",
        f"- **Worktree:** `{state.get('worktree', '-')}` (`{state.get('branch', '-')}`)",
        *(f"- **{label}:** {p.get('host')} `{p.get('model')}`, effort {p.get('effort') or '-'}" for label, p in role_rows(state)),
        f"- **Started:** {state.get('started_at', '-')}",
        f"- **Updated:** {state.get('updated_at', '-')}",
    ]
    if state.get("hub_url"):
        lines.append(f"- **ShipLoop Hub:** {state['hub_url']}/")
    if state.get("stop_reason"):
        lines.append(f"- **Stop reason:** {state['stop_reason']}")
    lines += ["", "## Rungs", ""]
    for rung in state.get("rungs") or []:
        lines.append(f"### {rung.get('case')} ({rung.get('role', 'case')}) — {rung.get('status', 'pending')}")
        for attempt in rung.get("attempts") or []:
            triage = attempt.get("triage") or {}
            lines.append(
                f"- Cycle {attempt.get('cycle')}: run={'PASS' if attempt.get('pass') else 'FAIL'}, "
                f"triage={triage.get('action', '-')}, "
                f"dir=`{attempt.get('run_dir', '-')}`, "
                f"learnings=`{attempt.get('learnings_commit', '-')}`"
            )
            if attempt.get("interrupted_fix"):
                rolled = attempt["interrupted_fix"]
                lines.append(
                    f"  - Interrupted fix rolled back to `{rolled.get('pre_fix_sha')}` "
                    f"(ref=`{rolled.get('ref') or '-'}`, patch=`{rolled.get('patch') or '-'}`)"
                )
            if attempt.get("fix"):
                fix = attempt["fix"]
                attempts_line = fix_attempts(fix)
                lines.append(
                    f"  - Fix ({fix.get('mode')}): {fix.get('status')} "
                    f"commit=`{fix.get('commit', '-')}`" + (f" ({attempts_line})" if attempts_line else "")
                )
                lines += [f"    - {pair}" for pair in symptom_pairs(attempt)]
            for note in _recorded_notes(triage):
                lines.append(f"  - {note[0].upper()}{note[1:]}")
            for challenge in triage.get("owner_challenges") or []:
                lines.append(f"  - Owner challenge ({challenge.get('routing')}): {challenge.get('title')}")
            for harness_item in triage.get("harness") or []:
                lines.append(f"  - Harness note: {harness_item.get('title')}")
            for disp in triage.get("disputed") or []:
                lines.append(f"  - Disputed/unknown ({disp.get('status')}): {disp.get('title')}")
        lines.append("")
    if state.get("open_defects"):
        lines += ["## Open Defect Ledger", ""]
        for d in state["open_defects"]:
            lines.append(
                f"- `{d.get('id')}` ({d.get('case')} c{d.get('discovered_cycle')}): "
                f"status=`{d.get('status')}`, fix=`{d.get('fix_commit') or '-'}`, verified=`{d.get('verified_cycle') or '-'}`"
            )
        lines.append("")
    if state.get("holistic_audit"):
        ha = state["holistic_audit"]
        lines += [
            "## Holistic Health Scorecard",
            "",
            f"- **Holistic gate:** {'PASS' if ha.get('gate_pass') else 'FAIL'}",
            f"- **Unresolved open defects:** {len(ha.get('unresolved_open_defects') or [])}",
            f"- **Unresolved hard invariants:** {len(ha.get('unresolved_hard_invariants') or [])}",
            f"- **Escalated recurring items:** {len(ha.get('escalated_recurring') or [])}",
            "",
        ]
        for row in ha.get("rung_health") or []:
            mr = ratio_with_rule(row.get("mutation_ratio"), row.get("mutation_operator_id"))
            lr = ratio_with_rule(row.get("loaded_mutation_ratio"), row.get("mutation_operator_id"))
            lines.append(
                f"- `{row.get('case')}` c{row.get('cycle')}: status={row.get('status')}, cycles={row.get('cycles')}, "
                f"turns={row.get('turns')}, cli_failures={row.get('cli_failures')}, truncs={row.get('truncations')}, "
                f"script_edits={row.get('script_edits')}, resets={row.get('silent_resets')}, "
                f"mut={mr}, loaded_mut={lr}, uncov_js={row.get('uncovered_client_js_lines')}"
            )
        lines.append("")
    if state.get("confirmation_smoke"):
        smoke = state["confirmation_smoke"]
        lines += [
            "## Final Confirmation Smoke",
            "",
            f"- Case `{smoke.get('case')}`: {'PASS' if smoke.get('pass') else 'FAIL'} "
            f"(dir=`{smoke.get('run_dir', '-')}`, learnings=`{smoke.get('learnings_commit', '-')}`)",
            "",
        ]
    if state.get("delivery"):
        dlv = state["delivery"]
        lines += [
            "## Autopilot Delivery",
            "",
            f"- Status: {dlv.get('status', '-')}",
        ]
        if dlv.get("followup_command"):
            lines.append(f"- Follow-up: `{dlv['followup_command']}`")
        if dlv.get("error"):
            lines.append(f"- Detail: {dlv['error']}")
        lines.append("")
    return "\n".join(lines)


def render_voyage_html(state: Mapping[str, Any]) -> str:
    status = str(state.get("status", "running"))
    is_pass = status in ("PASS", "DELIVERED", "PUSHED_REFRESH_DEFERRED")
    is_fail = status.startswith("HALT") or status == "FAILED"
    pill_bg = (
        "rgba(52, 211, 153, 0.16)" if is_pass
        else ("rgba(248, 113, 113, 0.16)" if is_fail else "rgba(56, 189, 248, 0.16)")
    )
    pill_fg = "#34d399" if is_pass else ("#f87171" if is_fail else "#7dd3fc")

    rows: list[str] = []
    for rung in state.get("rungs") or []:
        attempts = rung.get("attempts") or []
        if not attempts:
            rows.append(
                f"<tr><td><strong>{html.escape(str(rung.get('case')))}</strong>"
                f"<div class='sub'>{html.escape(str(rung.get('role', 'case')))}</div></td>"
                f"<td>{html.escape(str(rung.get('status', 'pending')))}</td>"
                "<td>-</td><td>-</td><td>-</td><td>-</td></tr>"
            )
            continue
        for attempt in attempts:
            triage = attempt.get("triage") or {}
            fix = attempt.get("fix") or {}
            notes: list[str] = []
            if attempt.get("interrupted_fix"):
                rolled = attempt["interrupted_fix"]
                notes.append(
                    f"interrupted fix rolled back to {rolled.get('pre_fix_sha')}: "
                    f"ref {rolled.get('ref') or '-'}, patch {rolled.get('patch') or '-'}"
                )
            for ch in triage.get("owner_challenges") or []:
                notes.append(f"owner({ch.get('routing')}): {ch.get('title')}")
            for hi in triage.get("harness") or []:
                notes.append(f"harness: {hi.get('title')}")
            for disp in triage.get("disputed") or []:
                notes.append(f"{disp.get('status')}: {disp.get('title')}")
            notes += _recorded_notes(triage)
            notes_html = "<br/>".join(html.escape(n) for n in notes) if notes else "<span class='muted'>-</span>"
            fix_lines = [f"{fix.get('mode')}: {fix.get('status')} ({fix.get('commit') or '-'})"] if fix else ["-"]
            if fix and fix_attempts(fix):
                fix_lines.append(fix_attempts(fix))
            fix_lines += symptom_pairs(attempt)
            run_str = "PASS" if attempt.get("pass") else "FAIL"
            rows.append(
                f"<tr><td><strong>{html.escape(str(rung.get('case')))}</strong>"
                f"<div class='sub'>c{html.escape(str(attempt.get('cycle')))} · {html.escape(str(rung.get('role', 'case')))}</div></td>"
                f"<td>{html.escape(run_str)} ({html.escape(str(rung.get('status', '-')))})</td>"
                f"<td>{html.escape(str(triage.get('action', '-')))}</td>"
                f"<td>{'<br/>'.join(html.escape(line) for line in fix_lines)}</td>"
                f"<td><code>{html.escape(str(attempt.get('learnings_commit') or '-'))}</code></td>"
                f"<td>{notes_html}</td></tr>"
            )

    hub_html = (
        f"<a href='{html.escape(str(state['hub_url']))}/'>{html.escape(str(state['hub_url']))}/</a>"
        if state.get("hub_url") else "<span class='muted'>none</span>"
    )
    stop_html = (
        f"<div class='meta'>Detail: {html.escape(str(state['stop_reason']))}</div>"
        if state.get("stop_reason") else ""
    )
    roles_html = (
        "<div class='meta'>Roles: " + " · ".join(
            f"{html.escape(label.lower())} <code>{html.escape(str(p.get('host')))}</code> "
            f"<code>{html.escape(str(p.get('model')))}</code> {html.escape(str(p.get('effort') or '-'))}"
            for label, p in role_rows(state)
        ) + "</div>"
        if role_rows(state) else ""
    )
    confirmation_html = ""
    if state.get("confirmation_smoke"):
        smoke = state["confirmation_smoke"]
        outcome = "PASS" if smoke.get("pass") else "FAIL"
        confirmation_html = (
            "<h2>Final Confirmation Smoke</h2>"
            f"<div class='meta'>Case <code>{html.escape(str(smoke.get('case', '-')))}</code>: "
            f"<strong>{outcome}</strong> "
            f"(dir=<code>{html.escape(str(smoke.get('run_dir', '-')))}</code>, "
            f"learnings=<code>{html.escape(str(smoke.get('learnings_commit', '-')))}</code>)</div>"
        )
    delivery_html = ""
    if state.get("delivery"):
        dlv = state["delivery"]
        parts = [f"<li>Status: <strong>{html.escape(str(dlv.get('status', '-')))}</strong></li>"]
        if dlv.get("followup_command"):
            parts.append(
                f"<li>Follow-up: <code>{html.escape(str(dlv['followup_command']))}</code></li>"
            )
        if dlv.get("error"):
            parts.append(f"<li>Detail: {html.escape(str(dlv['error']))}</li>")
        delivery_html = f"<h2>Autopilot Delivery</h2><ul>{''.join(parts)}</ul>"
    holistic_html = ""
    if state.get("holistic_audit"):
        ha = state["holistic_audit"]
        h_rows = []
        for row in ha.get("rung_health") or []:
            mr = ratio_with_rule(row.get("mutation_ratio"), row.get("mutation_operator_id"))
            lr = ratio_with_rule(row.get("loaded_mutation_ratio"), row.get("mutation_operator_id"))
            h_rows.append(
                f"<tr><td><code>{html.escape(str(row.get('case')))}</code> c{html.escape(str(row.get('cycle')))}</td>"
                f"<td>{html.escape(str(row.get('status')))}</td>"
                f"<td>{html.escape(str(row.get('cycles')))}</td>"
                f"<td>{html.escape(str(row.get('turns') if row.get('turns') is not None else '-'))}</td>"
                f"<td>{html.escape(str(row.get('cli_failures')))}</td>"
                f"<td>{html.escape(str(row.get('truncations') if row.get('truncations') is not None else '-'))}</td>"
                f"<td>{html.escape(str(row.get('script_edits')))}</td>"
                f"<td>{html.escape(str(row.get('silent_resets')))}</td>"
                f"<td>{html.escape(mr)} / {html.escape(lr)}</td>"
                f"<td>{html.escape(str(row.get('uncovered_client_js_lines')))}</td></tr>"
            )
        gate_label = "PASS" if ha.get("gate_pass") else "FAIL"
        holistic_html = (
            "<h2>Holistic Health Scorecard</h2>"
            f"<div class='meta'>Gate: <strong>{gate_label}</strong> · "
            f"Unresolved defects: {len(ha.get('unresolved_open_defects') or [])} · "
            f"Hard invariants: {len(ha.get('unresolved_hard_invariants') or [])} · "
            f"Escalated recurring: {len(ha.get('escalated_recurring') or [])}</div>"
            "<table><thead><tr><th>Case</th><th>Status</th><th>Cycles</th><th>Turns</th><th>CLI Fails</th>"
            "<th>Truncs</th><th>Script Edits</th><th>Silent Resets</th><th>Mut / Loaded</th><th>Uncov JS Lines</th></tr></thead>"
            f"<tbody>{''.join(h_rows)}</tbody></table>"
        )
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'/>"
        "<title>Sail the ShipLoop — Voyage Summary</title>"
        "<style>"
        "body{font-family:-apple-system,BlinkMacSystemFont,Inter,sans-serif;background:#070b14;color:#e2e8f0;padding:24px;}"
        ".card{max-width:1280px;margin:0 auto;background:rgba(15,23,42,.88);border:1px solid rgba(148,163,184,.18);"
        "border-radius:16px;padding:20px;box-shadow:0 18px 40px rgba(0,0,0,.45);}"
        "h1{font-size:1.3rem;margin:0 0 8px 0;display:flex;align-items:center;gap:10px;flex-wrap:wrap;}"
        ".pill{padding:4px 10px;border-radius:999px;font-size:.75rem;font-weight:700;}"
        ".meta{color:#94a3b8;font-size:.82rem;margin-bottom:12px;}"
        ".sub{color:#94a3b8;font-size:.74rem;margin-top:3px;}"
        "table{width:100%;border-collapse:collapse;font-size:.84rem;}"
        "th,td{padding:9px 10px;border-bottom:1px solid rgba(148,163,184,.14);text-align:left;vertical-align:top;}"
        "th{color:#94a3b8;font-size:.72rem;text-transform:uppercase;letter-spacing:.05em;}"
        "code{background:rgba(148,163,184,.14);padding:1px 6px;border-radius:5px;font-size:.85em;}"
        "a{color:#38bdf8;text-decoration:none;} a:hover{text-decoration:underline;} .muted{color:#64748b;}"
        "</style></head><body><div class='card'>"
        f"<h1><span class='pill' style='background:{pill_bg};color:{pill_fg}'>{html.escape(status)}</span>"
        f"Sail the ShipLoop ({html.escape(str(state.get('campaign_id', '')))})</h1>"
        f"<div class='meta'>Plan: <code>{html.escape(str(state.get('source_label', '')))}</code> · "
        f"Branch: <code>{html.escape(str(state.get('branch', '')))}</code> · "
        f"Hub: {hub_html} · Updated: {html.escape(str(state.get('updated_at', '')))}</div>"
        f"{roles_html}{stop_html}"
        "<table><thead><tr><th>Rung / Cycle</th><th>Run</th><th>Triage</th><th>Fix</th>"
        "<th>Learnings Commit</th><th>Preserved Notes</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
        f"{holistic_html}{confirmation_html}{delivery_html}"
        "</div></body></html>\n"
    )


def _scrub_obj(value: Any) -> Any:
    """Recursively scrub credential-bearing strings without corrupting JSON structure or non-strings."""
    if isinstance(value, str):
        return runner.scrub(value)
    if isinstance(value, list):
        return [_scrub_obj(item) for item in value]
    if isinstance(value, dict):
        return {
            (runner.scrub(k) if isinstance(k, str) else k): _scrub_obj(v)
            for k, v in value.items()
        }
    return value


def write_voyage_artifacts(output_dir: Path, state: Mapping[str, Any]) -> None:
    """Scrub credentials and atomically write voyage-state.json, voyage-log.md, and voyage-summary.html."""
    scrubbed_state = _scrub_obj(state)
    state_json = json.dumps(scrubbed_state, indent=2, ensure_ascii=False) + "\n"
    log_md = runner.scrub(render_voyage_markdown(scrubbed_state))
    summary_html = runner.scrub(render_voyage_html(scrubbed_state))
    atomic_write(output_dir / "voyage-state.json", state_json)
    atomic_write(output_dir / "voyage-log.md", log_md)
    atomic_write(output_dir / "voyage-summary.html", summary_html)
