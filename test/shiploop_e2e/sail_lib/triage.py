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

NON_TRIVIAL_REITERATE = "NON_TRIVIAL_REITERATE"
TRIVIAL_DIRECT_FIX = "TRIVIAL_DIRECT_FIX"
PASS_ADVANCE = "PASS_ADVANCE"
HALT_FAILED = "HALT_FAILED"


def _review_and_judge_valid(review: Mapping[str, Any], verdict: Mapping[str, Any]) -> bool:
    checked = review_module.validity(dict(review), {"status": "exited", "returncode": 0})
    if checked.get("status") != "valid" or checked.get("discovery_qualified") is not True:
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


def admitted_trivial(review: Mapping[str, Any], verdict: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Admit supported, aligned, candidate-scoped minor ShipLoop discoveries without altering judge.py."""
    if not _review_and_judge_valid(review, verdict):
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
) -> dict[str, Any]:
    """Classify one completed rung attempt into one of four explicit actions."""
    routes = judge.admitted(dict(review), dict(verdict))
    non_trivial = list(routes.get("implementation") or [])
    trivial = admitted_trivial(review, verdict)
    passed = bool(result.get("pass"))

    assessments = verdict.get("assessments") if isinstance(verdict.get("assessments"), list) else []
    by_id = {
        item.get("id"): item
        for item in assessments
        if isinstance(item, Mapping) and isinstance(item.get("id"), str)
    }
    disputed = []
    for finding in review.get("discoveries") or []:
        if not isinstance(finding, Mapping):
            continue
        ass = by_id.get(finding.get("id"))
        if isinstance(ass, Mapping) and ass.get("status") in ("disputed", "unknown"):
            disputed.append({"id": finding.get("id"), "title": finding.get("title"), "status": ass.get("status")})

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
        "assessment_valid": _review_and_judge_valid(review, verdict),
        "non_trivial": non_trivial,
        "trivial": trivial,
        "owner_challenges": list(routes.get("owner_challenges") or []),
        "harness": list(routes.get("harness") or []),
        "disputed": disputed,
    }
