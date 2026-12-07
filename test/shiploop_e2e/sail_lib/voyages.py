"""Voyage catalog loading, resolution, and formatting for sail.py."""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

HARNESS = Path(__file__).resolve().parents[1]
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import ladder  # noqa: E402

VOYAGES_FILE = Path(__file__).resolve().with_name("voyages.json")
DEFAULT_VOYAGE = "voyage"


def load_voyages(path: Path | None = None) -> dict[str, Any]:
    target = path or VOYAGES_FILE
    raw = json.loads(target.read_text(encoding="utf-8"))
    return {k: v for k, v in raw.items() if not str(k).startswith("_") and isinstance(v, dict)}


def resolve_voyage_plan(
    *,
    voyage_name: str | None = None,
    suite_name: str | None = None,
    cases_arg: str | None = None,
    include_hosted: Sequence[str] = (),
    catalog: Mapping[str, Any] | None = None,
    voyages: Mapping[str, Any] | None = None,
    suites: Mapping[str, Any] | None = None,
    verify_auto_hub_gate: bool | None = None,
) -> dict[str, Any]:
    """Resolve an ordered voyage plan from --voyage, --suite, --cases, and --include-hosted."""
    chosen = sum(1 for item in (voyage_name, suite_name, cases_arg) if item is not None)
    if chosen > 1:
        raise ValueError("pass at most one of --voyage, --suite, or --cases")

    catalog_map = dict(catalog) if catalog is not None else ladder.load_cases()
    voyages_map = dict(voyages) if voyages is not None else load_voyages()
    suites_map = dict(suites) if suites is not None else ladder.load_suites()
    hosted = [item.strip() for item in include_hosted if item.strip()]
    explicit_voyage = voyage_name is not None

    if voyage_name is None and suite_name is None and cases_arg is None and not hosted:
        voyage_name = DEFAULT_VOYAGE

    raw_items: list[tuple[str, str]] = []
    spec: Mapping[str, Any] | None = None
    source_label: str | None = None
    voyage_hosted: list[str] = []

    if voyage_name is not None:
        if voyage_name.startswith("_") or voyage_name not in voyages_map:
            known = ", ".join(sorted(voyages_map))
            raise ValueError(f"unknown voyage {voyage_name!r}; known: {known}")
        spec = voyages_map[voyage_name]
        source_label = f"voyage:{voyage_name}"
        gates = list(spec.get("gate") or ())
        main_cases = [c for c in (spec.get("cases") or ()) if c not in gates]
        voyage_hosted = [str(c).strip() for c in (spec.get("hosted") or ()) if str(c).strip()]
        if voyage_hosted and not explicit_voyage:
            raise ValueError(
                f"default voyage {voyage_name!r} cannot implicitly run hosted-platform cases "
                f"{', '.join(voyage_hosted)}; select a hosted voyage explicitly or pass --include-hosted"
            )
        raw_items = [(c, "gate") for c in gates] + [(c, "case") for c in main_cases]
        hosted = list(dict.fromkeys([*voyage_hosted, *hosted]))
    elif suite_name is not None:
        spec = suites_map.get(suite_name) if isinstance(suites_map.get(suite_name), Mapping) else None
        source_label = f"suite:{suite_name}"
        gates, main_cases = ladder.expand_suite(suite_name, suites_map)
        raw_items = [(c, "gate") for c in gates] + [(c, "case") for c in main_cases]
    elif cases_arg is not None:
        requested = [item.strip() for item in cases_arg.split(",") if item.strip()]
        if not requested and not hosted:
            raise ValueError("voyage requires at least one case via --voyage, --suite, --cases, or --include-hosted")
        source_label = "cases"
        raw_items = [(c, "case") for c in requested]
    else:
        source_label = "hosted"

    for name, _ in raw_items:
        if name not in catalog_map:
            raise ValueError(f"unknown E2E case {name!r}")
        if catalog_map[name].get("platform"):
            via = source_label or "--cases"
            raise ValueError(
                f"hosted-platform case {name!r} cannot run in {via}; pass --include-hosted {name} explicitly"
            )
    for name in hosted:
        if name not in catalog_map:
            raise ValueError(f"unknown E2E case {name!r}")

    ordered: list[tuple[str, str]] = []
    seen: set[str] = set()
    for name, role in [*raw_items, *[(h, "hosted") for h in hosted]]:
        if name not in seen:
            seen.add(name)
            ordered.append((name, role))
    if not ordered:
        raise ValueError("voyage plan resolved to zero cases")

    use_auto_hub_gate = (
        bool(verify_auto_hub_gate)
        if verify_auto_hub_gate is not None
        else bool(spec and spec.get("verify_auto_hub_gate"))
    )

    seen_before: set[str] = set()
    rungs: list[dict[str, Any]] = []
    for name, role in ordered:
        follows = catalog_map[name].get("follows")
        if follows and follows not in seen_before:
            raise ValueError(
                f"case {name!r} follows {follows!r}, which must appear earlier in the voyage"
            )
        seen_before.add(name)
        rungs.append({
            "case": name,
            "role": role,
            "follows": follows,
            "platform": bool(catalog_map[name].get("platform")),
            "verify_auto_hub": bool(role == "gate" and use_auto_hub_gate),
        })

    if use_auto_hub_gate and not any(r["role"] == "gate" for r in rungs):
        for rung in rungs:
            if not rung["platform"]:
                rung["verify_auto_hub"] = True
                break

    return {
        "voyage": voyage_name,
        "suite": suite_name,
        "source_label": source_label,
        "description": (spec or {}).get("description") if spec else None,
        "verify_auto_hub_gate": bool(use_auto_hub_gate and any(r["verify_auto_hub"] for r in rungs)),
        "rungs": rungs,
    }


def format_voyages_list(
    voyages: Mapping[str, Any] | None = None,
    suites: Mapping[str, Any] | None = None,
) -> str:
    voyages_map = dict(voyages) if voyages is not None else load_voyages()
    lines = ["Available ShipLoop sea-trial voyages (sail_lib/voyages.json):"]
    for name, spec in voyages_map.items():
        if str(name).startswith("_") or not isinstance(spec, Mapping):
            continue
        gates = list(spec.get("gate") or ())
        cases = [c for c in (spec.get("cases") or ()) if c not in gates]
        hosted = [str(c).strip() for c in (spec.get("hosted") or ()) if str(c).strip()]
        parts: list[str] = []
        if gates:
            parts.append(f"gate: {', '.join(gates)}")
        parts.append(f"cases: {', '.join(cases) if cases else '(none)'}")
        if hosted:
            parts.append(f"hosted: {', '.join(hosted)}")
        if spec.get("verify_auto_hub_gate"):
            parts.append("auto-hub-gate")
        default_tag = " [default]" if name == DEFAULT_VOYAGE else ""
        desc = f" — {spec['description']}" if spec.get("description") else ""
        lines.append(f"  {name:<18}{default_tag} {' | '.join(parts)}{desc}")
    lines.append("")
    lines.append(ladder.format_suites_list(suites))
    return "\n".join(lines)
