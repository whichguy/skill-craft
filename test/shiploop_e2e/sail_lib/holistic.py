"""Pure deterministic cross-run holistic audit & health scorecard for Sail campaigns."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from . import report


def _load_attempt_dossier(attempt: Mapping[str, Any]) -> dict[str, Any]:
    run_dir = attempt.get("run_dir")
    if isinstance(run_dir, str) and run_dir:
        dp = Path(run_dir) / "anomaly-dossier.json"
        if dp.is_file():
            try:
                data = json.loads(dp.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except (OSError, ValueError):
                pass
    summary = attempt.get("dossier")
    return dict(summary) if isinstance(summary, Mapping) else {}


def _load_attempt_metrics(attempt: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    run_dir = attempt.get("run_dir")
    if not isinstance(run_dir, str) or not run_dir:
        return {}, {}
    rp = Path(run_dir)
    met: dict[str, Any] = {}
    res: dict[str, Any] = {}
    for fname, dest in (("metrics.json", met), ("result.json", res)):
        fp = rp / fname
        if fp.is_file():
            try:
                loaded = json.loads(fp.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    dest.update(loaded)
            except (OSError, ValueError):
                pass
    return res, met


def _signal_map(dossier: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {
        str(s["signal_id"]): s
        for s in (dossier.get("signals") or [])
        if isinstance(s, Mapping) and isinstance(s.get("signal_id"), str)
    }


def _mutation_fields(
    res: Mapping[str, Any], dossier: Mapping[str, Any]
) -> tuple[float | None, float | None, str | None, int]:
    """The ratio, the loaded ratio, the scoring rule both belong to (``operator_id``) and the uncovered page-script lines."""
    mut = ((res.get("quality") or {}).get("mutation")) or {}
    ratio = mut.get("ratio") if mut.get("observed") else None
    loaded_ratio = mut.get("loaded_ratio") if mut.get("observed") else None
    operator_id = mut.get("operator_id") if mut.get("observed") else None
    uncovered = sum(int(u.get("inline_script_lines") or 0) for u in (mut.get("uncovered") or []) if isinstance(u, Mapping))
    emb = _signal_map(dossier).get("SIG-QUALITY-EMBEDDED-SCRIPT-UNMUTATED")
    if emb:
        for sample in emb.get("samples") or []:
            # Samples look like "src/page.js (692 template lines)"
            parts = str(sample).split("(")
            if len(parts) >= 2:
                num = "".join(ch for ch in parts[-1].split()[0] if ch.isdigit())
                if num:
                    uncovered += int(num)
    return ratio, loaded_ratio, operator_id, uncovered


def build_holistic_audit(campaign_dir: Path, state: Mapping[str, Any]) -> dict[str, Any]:
    """Deterministically aggregate rung health, open defects, recurrence, and gate readiness across a voyage."""
    rungs = list(state.get("rungs") or [])
    rung_rows: list[dict[str, Any]] = []
    unresolved_hard_invariants: list[dict[str, Any]] = []
    owner_challenges: list[dict[str, Any]] = []
    harness_defects: list[dict[str, Any]] = []
    deferred_minor: list[dict[str, Any]] = []

    sig_rungs: dict[str, set[str]] = {}
    sig_runs: dict[str, int] = {}
    minor_rungs: dict[tuple[str, str], set[str]] = {}
    minor_runs: dict[tuple[str, str], int] = {}
    minor_titles: dict[tuple[str, str], str] = {}

    for rung in rungs:
        case = str(rung.get("case") or "-")
        attempts = list(rung.get("attempts") or [])
        final_att = attempts[-1] if attempts else {}
        final_dossier = _load_attempt_dossier(final_att)
        sig_by_id = _signal_map(final_dossier)

        for sid in final_dossier.get("hard_invariant_ids") or []:
            if rung.get("status") == "PASS":
                unresolved_hard_invariants.append({
                    "case": case,
                    "cycle": final_att.get("cycle"),
                    "signal_id": sid,
                    "title": (sig_by_id.get(sid) or {}).get("title", sid),
                })

        # One health row per cycle: a cycle a fix followed is in the audit too, not only the rung's last one. A rung that
        # never ran has one row with no cycle.
        for att in attempts or [{}]:
            att_dossier = _load_attempt_dossier(att)
            att_res, att_met = _load_attempt_metrics(att)
            ratio, loaded_ratio, operator_id, uncovered_lines = _mutation_fields(att_res, att_dossier)
            fid = att_met.get("fidelity") if isinstance(att_met.get("fidelity"), Mapping) else {}
            script_edits = [
                e for e in ((fid.get("edits") or {}).get("script_owned") or [])
                if isinstance(e, Mapping) and not str(e.get("target") or "").rstrip("\"'` ").endswith("\u2026")
            ]
            rung_rows.append({
                "case": case,
                "cycle": att.get("cycle"),
                "status": rung.get("status", "pending"),
                "cycles": len(attempts),
                "turns": att_met.get("turns"),
                "cli_failures": len(att_met.get("shiploop_failures") or []),
                "truncations": att_met.get("truncated_outputs"),
                "script_edits": len(script_edits),
                "silent_resets": len(att_met.get("inferred_context_resets") or []),
                "mutation_ratio": ratio,
                "loaded_mutation_ratio": loaded_ratio,
                "mutation_operator_id": operator_id,
                "uncovered_client_js_lines": uncovered_lines,
            })

            for sig in att_dossier.get("signals") or []:
                if not isinstance(sig, Mapping) or sig.get("tier") not in ("hard_invariant", "high", "medium"):
                    continue
                sid = str(sig["signal_id"])
                sig_runs[sid] = sig_runs.get(sid, 0) + 1
                sig_rungs.setdefault(sid, set()).add(case)

            triage = att.get("triage") if isinstance(att.get("triage"), Mapping) else {}
            for item in triage.get("owner_challenges") or []:
                if isinstance(item, Mapping):
                    owner_challenges.append({"case": case, "cycle": att.get("cycle"), **dict(item)})
            for item in triage.get("harness") or []:
                if isinstance(item, Mapping):
                    harness_defects.append({"case": case, "cycle": att.get("cycle"), **dict(item)})
            for item in triage.get("deferred_minor") or []:
                if isinstance(item, Mapping):
                    deferred_minor.append({"case": case, "cycle": att.get("cycle"), **dict(item)})
                    files = item.get("files") or []
                    base = Path(str(files[0])).name if files else "shiploop"
                    key = (base, str(item.get("title") or item.get("id") or "minor")[:64])
                    minor_runs[key] = minor_runs.get(key, 0) + 1
                    minor_rungs.setdefault(key, set()).add(case)
                    minor_titles[key] = str(item.get("title") or key[1])

    escalated_recurring: list[dict[str, Any]] = []
    for sid, run_cnt in sorted(sig_runs.items()):
        r_set = sorted(sig_rungs.get(sid) or ())
        if len(r_set) >= 2 or run_cnt >= 3:
            escalated_recurring.append({
                "kind": "signal",
                "key": sid,
                "rungs": r_set,
                "runs": run_cnt,
            })
    for key, run_cnt in sorted(minor_runs.items()):
        r_set = sorted(minor_rungs.get(key) or ())
        if len(r_set) >= 2 or run_cnt >= 3:
            escalated_recurring.append({
                "kind": "minor_finding",
                "key": f"{key[0]}: {minor_titles[key]}",
                "rungs": r_set,
                "runs": run_cnt,
            })

    open_defects = [dict(d) for d in (state.get("open_defects") or []) if isinstance(d, Mapping)]
    # Settled: the fix's symptom is gone on the next run of its case, or the fix was rolled back on a rung whose run passed
    # (recorded; the voyage sails on). Open, fixed but not yet counted, came back and not reached hold the gate.
    unresolved_defects = [
        d for d in open_defects
        if d.get("status") not in ("verified", "fix_rejected")
    ]
    gate_pass = not unresolved_defects and not unresolved_hard_invariants

    audit = {
        "schema": "shiploop-sail-holistic/v1",
        "campaign_id": state.get("campaign_id"),
        "gate_pass": gate_pass,
        "rung_health": rung_rows,
        "open_defects": open_defects,
        "unresolved_open_defects": unresolved_defects,
        "unresolved_hard_invariants": unresolved_hard_invariants,
        "escalated_recurring": escalated_recurring,
        "owner_challenges_count": len(owner_challenges),
        "harness_defects_count": len(harness_defects),
        "deferred_minor_count": len(deferred_minor),
    }

    md_lines = [
        f"# Holistic Voyage Audit ({state.get('campaign_id', '-')})",
        "",
        f"- **Holistic gate:** {'PASS' if gate_pass else 'FAIL'}",
        f"- **Unresolved open defects:** {len(unresolved_defects)}",
        f"- **Unresolved hard invariants on passing rungs:** {len(unresolved_hard_invariants)}",
        f"- **Escalated recurring items (>=2 rungs or >=3 runs):** {len(escalated_recurring)}",
        "",
        "## Per-Cycle Health",
        "",
        "| Case | Cycle | Status | Cycles | Turns | CLI Fails | Truncs | Script Edits | Silent Resets | Mut Ratio | Loaded Ratio | Mut Rule | Uncov JS Lines |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |",
    ]
    for row in rung_rows:
        mr = f"{row['mutation_ratio']:.4f}" if isinstance(row["mutation_ratio"], (int, float)) else "-"
        lr = f"{row['loaded_mutation_ratio']:.4f}" if isinstance(row["loaded_mutation_ratio"], (int, float)) else "-"
        md_lines.append(
            f"| `{row['case']}` | {row['cycle'] if row['cycle'] is not None else '-'} | {row['status']} | {row['cycles']} | {row['turns'] if row['turns'] is not None else '-'} | "
            f"{row['cli_failures']} | {row['truncations'] if row['truncations'] is not None else '-'} | "
            f"{row['script_edits']} | {row['silent_resets']} | {mr} | {lr} | {row['mutation_operator_id'] or '-'} | "
            f"{row['uncovered_client_js_lines']} |"
        )
    if escalated_recurring:
        md_lines += ["", "## Escalated Recurring Signals & Findings", ""]
        for rec in escalated_recurring:
            md_lines.append(f"- **[{rec['kind']}]** `{rec['key']}` — runs={rec['runs']}, rungs={rec['rungs']}")
    report.atomic_write(campaign_dir / "voyage-holistic-audit.json", json.dumps(audit, indent=2, ensure_ascii=False) + "\n")
    report.atomic_write(campaign_dir / "voyage-holistic-audit.md", "\n".join(md_lines) + "\n")
    return audit
