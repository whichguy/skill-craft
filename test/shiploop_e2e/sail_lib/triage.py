"""Exhaustive 4-way triage over run result, v2 review, and independent judge verdict."""
from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Mapping

HARNESS = Path(__file__).resolve().parents[1]
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import boundary  # noqa: E402
import judge  # noqa: E402
import review as review_module  # noqa: E402

from . import dossier as dossier_mod  # noqa: E402

NON_TRIVIAL_REITERATE = "NON_TRIVIAL_REITERATE"
TRIVIAL_DIRECT_FIX = "TRIVIAL_DIRECT_FIX"
PASS_ADVANCE = "PASS_ADVANCE"
HALT_FAILED = "HALT_FAILED"

_ACCOUNTING_DISPOSITIONS = ("shiploop_defect", "expected_gate_catch", "harness_defect", "benign")


def signal_accounting_valid(
    review: Mapping[str, Any],
    dossier: Mapping[str, Any] | None,
) -> tuple[bool, list[str]]:
    """Verify every required hard_invariant/high dossier signal is accounted for without invalid benign dismissals."""
    required = dossier_mod.required_accounting_ids(dossier)
    if not required:
        return True, []
    hard_ids = dossier_mod.hard_invariant_ids(dossier)
    raw = review.get("signal_accounting")
    if not isinstance(raw, list):
        return False, ["review missing signal_accounting list for required dossier signals"]

    discovery_ids = {
        item.get("id")
        for item in (review.get("discoveries") or [])
        if isinstance(item, Mapping) and isinstance(item.get("id"), str) and item.get("id")
    }
    by_sig: dict[str, Mapping[str, Any]] = {}
    problems: list[str] = []
    for idx, entry in enumerate(raw):
        if not isinstance(entry, Mapping):
            problems.append(f"signal_accounting[{idx}] is not an object")
            continue
        sid = entry.get("signal_id")
        if not isinstance(sid, str) or not sid.strip():
            problems.append(f"signal_accounting[{idx}].signal_id missing")
            continue
        if sid in by_sig:
            problems.append(f"duplicate signal_accounting entry for {sid}")
            continue
        by_sig[sid] = entry
        disp = entry.get("disposition")
        reason = entry.get("reason")
        if disp not in _ACCOUNTING_DISPOSITIONS:
            problems.append(f"{sid}: invalid disposition {disp!r}")
        if not isinstance(reason, str) or not reason.strip():
            problems.append(f"{sid}: empty reason")
        if sid in hard_ids and disp == "benign":
            problems.append(f"{sid}: hard_invariant signal cannot be dismissed as benign")
        if disp in ("shiploop_defect", "harness_defect"):
            did = entry.get("discovery_id")
            if not isinstance(did, str) or did not in discovery_ids:
                problems.append(f"{sid}: disposition={disp} requires matching discovery_id in discoveries")
    missing = [sid for sid in required if sid not in by_sig]
    if missing:
        problems.append("missing signal_accounting for: " + ", ".join(missing))
    return (not problems), problems


def legacy_discovery_parity_valid(review: Mapping[str, Any]) -> tuple[bool, list[str]]:
    """Ensure material premise-keeping legacy findings are represented in v2 discoveries (M-2)."""
    disc_list = review.get("discoveries")
    if not isinstance(disc_list, list):
        return False, ["discoveries is not a list"]
    discovery_ids = {
        item.get("id")
        for item in disc_list
        if isinstance(item, Mapping) and isinstance(item.get("id"), str) and item.get("id")
    }
    problems: list[str] = []
    for cat in review_module.CATEGORIES:
        for idx, item in enumerate(review.get(cat) or []):
            if not isinstance(item, Mapping):
                continue
            did = item.get("discovery_id")
            if did not in (None, "") and (not isinstance(did, str) or did not in discovery_ids):
                problems.append(f"{cat}[{idx}].discovery_id={did!r} does not exist in discoveries")
    actionable_legacy = review_module.actionable(dict(review))
    if actionable_legacy:
        has_material_disc = any(
            isinstance(d, Mapping) and d.get("materiality") == "material"
            for d in disc_list
        )
        if not has_material_disc:
            problems.append(
                f"review reported {len(actionable_legacy)} material actionable legacy finding(s) "
                "with zero material v2 discoveries"
            )
    return (not problems), problems


def _review_and_judge_valid(
    review: Mapping[str, Any],
    verdict: Mapping[str, Any],
    *,
    dossier: Mapping[str, Any] | None = None,
) -> bool:
    checked = review_module.validity(dict(review), {"status": "exited", "returncode": 0})
    if checked.get("status") != "valid" or checked.get("discovery_qualified") is not True:
        return False
    acct_ok, _ = signal_accounting_valid(review, dossier)
    if not acct_ok:
        return False
    parity_ok, _ = legacy_discovery_parity_valid(review)
    if not parity_ok:
        return False
    if (verdict.get("validity") or {}).get("status") != "valid":
        return False
    try:
        identity = judge.review_sha256(Path("."), dict(review))
    except (OSError, ValueError):
        return False
    bound = judge.validity(
        {"review_sha256": verdict.get("review_sha256"), "assessments": verdict.get("assessments")},
        {"status": "exited", "returncode": 0},
        dict(review),
        identity,
    )
    return bound.get("status") == "valid"


def admitted_trivial(
    review: Mapping[str, Any],
    verdict: Mapping[str, Any],
    *,
    dossier: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Admit supported, aligned, candidate-scoped minor ShipLoop discoveries without altering judge.py."""
    if not _review_and_judge_valid(review, verdict, dossier=dossier):
        return []
    findings = review.get("discoveries") if isinstance(review.get("discoveries"), list) else []
    assessments = verdict.get("assessments") if isinstance(verdict.get("assessments"), list) else []
    by_id = {
        item.get("id"): item
        for item in assessments
        if isinstance(item, Mapping) and isinstance(item.get("id"), str)
    }

    admitted: list[dict[str, Any]] = []
    for finding in findings:
        if not isinstance(finding, Mapping):
            continue
        if finding.get("materiality") != "minor":
            continue
        if finding.get("target") != "shiploop" or finding.get("implementation_eligible") is not True:
            continue
        anchor = finding.get("mission_anchor")
        if not isinstance(anchor, Mapping):
            continue
        if anchor.get("clause_id") not in review_module.SPEC_CLAUSE_IDS:
            continue
        if anchor.get("relationship") not in ("supports", "extends"):
            continue
        files = finding.get("files")
        if not isinstance(files, list) or not files or any(
            not isinstance(p, str) or not boundary.candidate_path(p) for p in files
        ):
            continue
        assessment = by_id.get(finding.get("id"))
        if not isinstance(assessment, Mapping):
            continue
        # judge.validity() rejects disposition=='implement' for minor findings; 'defer' is the valid bound route.
        if assessment.get("status") != "supported" or assessment.get("disposition") not in ("defer", "implement"):
            continue
        item = dict(finding)
        item["judge_assessment"] = dict(assessment)
        admitted.append(item)
    return admitted


def triage_run(
    result: Mapping[str, Any],
    review: Mapping[str, Any],
    verdict: Mapping[str, Any],
    *,
    dossier: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify one completed rung attempt into one of four explicit actions."""
    routes = judge.admitted(dict(review), dict(verdict))
    non_trivial = list(routes.get("implementation") or [])
    trivial = admitted_trivial(review, verdict, dossier=dossier)
    passed = bool(result.get("pass"))

    assessments = verdict.get("assessments") if isinstance(verdict.get("assessments"), list) else []
    by_id = {
        item.get("id"): item
        for item in assessments
        if isinstance(item, Mapping) and isinstance(item.get("id"), str)
    }
    admitted_ids = {item.get("id") for item in non_trivial + trivial if isinstance(item.get("id"), str)}
    disputed = []
    deferred_minor = []
    for finding in review.get("discoveries") or []:
        if not isinstance(finding, Mapping):
            continue
        fid = finding.get("id")
        ass = by_id.get(fid)
        if isinstance(ass, Mapping) and ass.get("status") in ("disputed", "unknown"):
            disputed.append({"id": fid, "title": finding.get("title"), "status": ass.get("status")})
        elif (
            finding.get("target") == "shiploop"
            and finding.get("materiality") == "minor"
            and isinstance(ass, Mapping)
            and ass.get("status") == "supported"
            and fid not in admitted_ids
        ):
            deferred_minor.append({**dict(finding), "judge_assessment": dict(ass)})

    if non_trivial:
        action = NON_TRIVIAL_REITERATE
    elif passed and trivial:
        action = TRIVIAL_DIRECT_FIX
    elif passed:
        action = PASS_ADVANCE
    else:
        action = HALT_FAILED

    return {
        "action": action,
        "pass": passed,
        "assessment_valid": _review_and_judge_valid(review, verdict, dossier=dossier),
        "non_trivial": non_trivial,
        "trivial": trivial,
        "deferred_minor": deferred_minor,
        "owner_challenges": list(routes.get("owner_challenges") or []),
        "harness": list(routes.get("harness") or []),
        "disputed": disputed,
    }
