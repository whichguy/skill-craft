#!/usr/bin/env python3
"""Declarative E2E suite & validation ladder runner with a shared multi-run Campaign Hub.

Runs local E2E suites or explicit case lists in sequence (defaulting to the
``release-ladder`` batch suite: ``hello`` gate -> ``battleship`` -> ``checkers``), gating
hosted-platform cases behind ``--include-hosted``, optionally verifying ShipLoop's
standalone auto-Hub lifecycle on the gate rung before feeding remaining rungs into a
shared Campaign Hub (``SHIPLOOP_VIEWER_URL``), chaining ``follows`` predecessors via
``--continue-from``, supporting ``--resume``, and writing ``ladder-result.json`` plus
``ladder-summary.html`` with loaded-product mutation, health metrics, and baseline deltas.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import threading
from typing import Any, Mapping, Sequence

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = HERE / "cases.json"
SUITES = HERE / "suites.json"
DEFAULT_BASELINES = HERE / "baselines.jsonl"
RUN_PY = HERE / "run.py"
CLI = ROOT / "skills" / "shiploop" / "scripts" / "shiploop"
REFRESH_PY = ROOT / "scripts" / "release-refresh.py"

_URL_RE = re.compile(r"https?://[A-Za-z0-9.\[\]:-]+:\d+")
_RUN_URL_RE = re.compile(r"https?://[A-Za-z0-9.\[\]:-]+:\d+/runs/[^\s)\]>]+/?")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def load_cases() -> dict[str, Any]:
    import boundary  # the one reader of the case catalog (request files read into prompts)

    raw = boundary.read_catalog(CASES)
    return {k: v for k, v in raw.items() if not k.startswith("_") and isinstance(v, dict)}


def load_suites() -> dict[str, Any]:
    raw = json.loads(SUITES.read_text(encoding="utf-8"))
    return {k: v for k, v in raw.items() if not k.startswith("_") and isinstance(v, dict)}


def expand_suite(
    name: str,
    suites: Mapping[str, Any] | None = None,
    _seen: tuple[str, ...] = (),
) -> tuple[list[str], list[str]]:
    """Expand a suite's ``gate``, ``includes``, and ``cases`` in order without cycles or duplicates."""
    suites_map = suites if suites is not None else load_suites()
    if name in _seen:
        cycle = " -> ".join([*_seen, name])
        raise ValueError(f"cycle in suite includes: {cycle}")
    if name.startswith("_") or name not in suites_map or not isinstance(suites_map[name], Mapping):
        known = ", ".join(k for k in suites_map if not str(k).startswith("_"))
        raise ValueError(f"unknown suite {name!r}; known: {known}")
    spec = suites_map[name]
    gates: list[str] = []
    cases: list[str] = []

    def _add(target: list[str], items: Any) -> None:
        for item in items or ():
            if item not in target:
                target.append(item)

    _add(gates, spec.get("gate"))
    for inc in spec.get("includes") or ():
        if not isinstance(inc, str) or inc.startswith("_") or inc not in suites_map or not isinstance(suites_map[inc], Mapping):
            raise ValueError(f"suite {name!r} includes unknown suite {inc!r}")
        sub_gates, sub_cases = expand_suite(inc, suites_map, (*_seen, name))
        _add(gates, sub_gates)
        _add(cases, sub_cases)
    _add(cases, spec.get("cases"))
    cases = [c for c in cases if c not in gates]
    return gates, cases


def resolve_ladder(
    cases_arg: str,
    include_hosted: Sequence[str] = (),
    catalog: Mapping[str, Any] | None = None,
) -> list[str]:
    """Validate and order requested local + opt-in hosted cases; refuses unopted hosted cases."""
    catalog = dict(catalog) if catalog is not None else load_cases()
    requested = [item.strip() for item in cases_arg.split(",") if item.strip()]
    hosted = [item.strip() for item in include_hosted if item.strip()]
    if not requested and not hosted:
        raise ValueError("ladder requires at least one case via --cases or --include-hosted")
    for name in [*requested, *hosted]:
        if name not in catalog:
            raise ValueError(f"unknown E2E case {name!r}")
    for name in requested:
        if catalog[name].get("platform"):
            raise ValueError(
                f"hosted-platform case {name!r} cannot run in default --cases; pass --include-hosted {name} explicitly"
            )
    ordered: list[str] = []
    for name in [*requested, *hosted]:
        if name not in ordered:
            ordered.append(name)
    return ordered


def resolve_suite_plan(
    *,
    suite_name: str | None = None,
    cases_arg: str | None = None,
    include_hosted: Sequence[str] = (),
    catalog: Mapping[str, Any] | None = None,
    suites: Mapping[str, Any] | None = None,
    verify_auto_hub_gate: bool | None = None,
) -> dict[str, Any]:
    """Build an ordered execution plan from ``--suite`` (default ``release-ladder``) or ``--cases``."""
    if suite_name and cases_arg is not None:
        raise ValueError("pass either --suite or --cases, not both")
    catalog_map = dict(catalog) if catalog is not None else load_cases()
    suites_map = dict(suites) if suites is not None else load_suites()
    hosted = [item.strip() for item in include_hosted if item.strip()]

    if suite_name is None and cases_arg is None and not hosted:
        suite_name = "release-ladder"

    raw_items: list[tuple[str, str]] = []
    suite_spec: Mapping[str, Any] | None = None
    if suite_name is not None:
        suite_spec = suites_map.get(suite_name) if isinstance(suites_map.get(suite_name), Mapping) else None
        gate_cases, main_cases = expand_suite(suite_name, suites_map)
        raw_items = [(c, "gate") for c in gate_cases] + [(c, "case") for c in main_cases]
    elif cases_arg is not None:
        requested = [item.strip() for item in cases_arg.split(",") if item.strip()]
        if not requested and not hosted:
            raise ValueError("ladder requires at least one case via --suite, --cases, or --include-hosted")
        raw_items = [(c, "case") for c in requested]

    for name, _ in raw_items:
        if name not in catalog_map:
            raise ValueError(f"unknown E2E case {name!r}")
        if catalog_map[name].get("platform"):
            via = f"suite {suite_name!r}" if suite_name else "--cases"
            raise ValueError(
                f"hosted-platform case {name!r} cannot run in {via}; pass --include-hosted {name} explicitly"
            )
    for name in hosted:
        if name not in catalog_map:
            raise ValueError(f"unknown E2E case {name!r}")

    ordered: list[tuple[str, str]] = []
    seen_names: set[str] = set()
    for name, role in [*raw_items, *[(h, "hosted") for h in hosted]]:
        if name not in seen_names:
            seen_names.add(name)
            ordered.append((name, role))
    if not ordered:
        raise ValueError("ladder plan resolved to zero cases")

    use_auto_hub_gate = (
        bool(verify_auto_hub_gate)
        if verify_auto_hub_gate is not None
        else bool(suite_spec and suite_spec.get("verify_auto_hub_gate"))
    )

    seen_before: set[str] = set()
    rungs: list[dict[str, Any]] = []
    for name, role in ordered:
        follows = catalog_map[name].get("follows")
        if follows and follows not in seen_before:
            raise ValueError(
                f"case {name!r} follows {follows!r}, which must appear earlier in the ladder"
            )
        seen_before.add(name)
        rungs.append({
            "case": name,
            "role": role,
            "follows": follows,
            "verify_auto_hub": bool(role == "gate" and use_auto_hub_gate),
        })

    if use_auto_hub_gate and not any(r["role"] == "gate" for r in rungs):
        for rung in rungs:
            if not bool(catalog_map[rung["case"]].get("platform")):
                rung["verify_auto_hub"] = True
                break

    return {
        "suite": suite_name,
        "description": (suite_spec or {}).get("description") if suite_spec else None,
        "verify_auto_hub_gate": bool(use_auto_hub_gate and any(r["verify_auto_hub"] for r in rungs)),
        "rungs": rungs,
    }


def format_suites_list(suites: Mapping[str, Any] | None = None) -> str:
    """Format all named suites and their expanded gates/cases for ``--list-suites``."""
    suites_map = dict(suites) if suites is not None else load_suites()
    lines = ["Available E2E suites (suites.json):"]
    for name, spec in suites_map.items():
        if str(name).startswith("_") or not isinstance(spec, Mapping):
            continue
        gates, cases = expand_suite(name, suites_map)
        parts: list[str] = []
        if gates:
            parts.append(f"gate: {', '.join(gates)}")
        parts.append(f"cases: {', '.join(cases) if cases else '(none)'}")
        if spec.get("verify_auto_hub_gate"):
            parts.append("auto-hub-gate")
        kind = spec.get("kind", "suite")
        desc = f" — {spec['description']}" if spec.get("description") else ""
        lines.append(f"  {name:<16} [{kind}] {' | '.join(parts)}{desc}")
    return "\n".join(lines)


def check_marketplace_freshness(repo: Path = ROOT) -> None:
    """Refuse ``--source marketplace`` runs when local host plugins trail the checkout release."""
    done = subprocess.run(
        [sys.executable, "-B", str(REFRESH_PY), "--repo", str(repo), "--check-only"],
        capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL,
    )
    if done.returncode != 0:
        msg = (done.stdout + "\n" + done.stderr).strip()
        raise SystemExit(f"marketplace host refresh check failed (run scripts/release-refresh.py):\n{msg}")


def _viewer_env(base_env: Mapping[str, str], viewer_state_home: Path) -> dict[str, str]:
    env = dict(base_env)
    env["SHIPLOOP_STATE_HOME"] = str(viewer_state_home)
    env["SHIPLOOP_PROGRESS"] = "watch"
    return env


def start_campaign_hub(live_root: Path, viewer_state_home: Path, *, port: int = 0) -> str | None:
    """Start one detached ShipLoop Hub covering ``live_root`` and return its viewer URL (or None)."""
    viewer_state_home.mkdir(parents=True, exist_ok=True)
    env = _viewer_env(os.environ, viewer_state_home)
    done = subprocess.run(
        [
            sys.executable, "-B", str(CLI), "view", "--serve", "--background",
            "--port", str(port), "--runs-root", str(live_root), "--interval", "2",
        ],
        env=env, capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL,
    )
    if done.returncode != 0:
        return None
    viewer_json = viewer_state_home / "viewer.json"
    if viewer_json.is_file():
        try:
            data = json.loads(viewer_json.read_text(encoding="utf-8"))
            if isinstance(data.get("url"), str):
                return data["url"].rstrip("/")
        except (OSError, ValueError):
            pass
    match = _URL_RE.search(done.stdout)
    return match.group(0).rstrip("/") if match else None


def stop_campaign_hub(viewer_state_home: Path) -> bool:
    """Stop the Campaign Hub bound to ``viewer_state_home`` cleanly."""
    env = _viewer_env(os.environ, viewer_state_home)
    done = subprocess.run(
        [sys.executable, "-B", str(CLI), "view", "--stop-server"],
        env=env, capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL,
    )
    return done.returncode == 0


def verify_rung_auto_hub(
    rung_dir: Path,
    result_data: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify standalone auto-Hub started in Packet 1 and shut down cleanly by completion."""
    found_url: str | None = None
    packet_live_url = False
    runs_dir = rung_dir / ".shiploop-runs"
    if runs_dir.is_dir():
        packet_paths: list[Path] = []
        for child in sorted(runs_dir.iterdir()):
            pk_dir = child / "run" / "packets"
            if pk_dir.is_dir():
                packet_paths.extend(sorted(pk_dir.glob("*.md")))
                sent_dir = pk_dir / "sent"
                if sent_dir.is_dir():
                    packet_paths.extend(sorted(sent_dir.glob("*.md")))
        for pkt in packet_paths:
            try:
                text = pkt.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                if "Progress view:" in line and "auto-managed Hub" in line:
                    m = _RUN_URL_RE.search(line)
                    if m:
                        packet_live_url = True
                        found_url = m.group(0)
                        break
            if packet_live_url:
                break

    viewer_candidates = (
        rung_dir / "home" / ".local" / "state" / "shiploop" / "viewer.json",
        rung_dir / "state-home" / "viewer.json",
    )
    lingering_viewer_json = [str(p) for p in viewer_candidates if p.exists()]
    viewer_json_cleaned = not lingering_viewer_json

    res = result_data
    if res is None and (rung_dir / "result.json").is_file():
        try:
            res = json.loads((rung_dir / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            res = None
    lb = (res.get("left_behind") if isinstance(res, Mapping) else None) or {}
    reaped = lb.get("reaped") or []
    survived = lb.get("survived") or []
    no_left_behind = len(reaped) == 0 and len(survived) == 0

    passed = bool(packet_live_url and viewer_json_cleaned and no_left_behind)
    return {
        "checked": True,
        "pass": passed,
        "packet_live_url": packet_live_url,
        "url": found_url,
        "viewer_json_cleaned": viewer_json_cleaned,
        "lingering_viewer_json": lingering_viewer_json,
        "no_left_behind": no_left_behind,
    }


def load_baseline_index(path: Path | None) -> dict[str, list[dict[str, Any]]]:
    """Load passing baseline rows keyed by case name from a ``baselines.jsonl`` file."""
    index: dict[str, list[dict[str, Any]]] = {}
    if path is None or not path.is_file():
        return index
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return index
    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(row, dict) or not row.get("pass") or not row.get("case"):
            continue
        started = row.get("started")
        ended = row.get("ended")
        elapsed = row.get("elapsed_seconds")
        if elapsed is None and isinstance(started, (int, float)) and isinstance(ended, (int, float)):
            elapsed = round(float(ended) - float(started), 1)
        entry = {
            "case": row.get("case"),
            "host": row.get("host"),
            "model": row.get("model"),
            "elapsed_seconds": elapsed,
            "turns": row.get("turns"),
            "date": row.get("date") or row.get("ended"),
        }
        index.setdefault(str(row["case"]), []).append(entry)
    return index


def _match_baseline(
    index: Mapping[str, Sequence[Mapping[str, Any]]] | None,
    case_name: str | None,
    host: str | None,
    model: str | None,
) -> Mapping[str, Any] | None:
    if not index or not case_name:
        return None
    rows = index.get(case_name)
    if not rows:
        return None
    for row in reversed(rows):
        if row.get("host") == host and row.get("model") == model:
            return row
    for row in reversed(rows):
        if row.get("host") == host:
            return row
    return rows[-1]


def _collect_rung_artifacts(
    rung_dir: Path,
    *,
    baseline_index: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
    case_name: str | None = None,
    verify_auto_hub: bool = False,
) -> dict[str, Any]:
    artifacts: dict[str, Any] = {
        "result": str(rung_dir / "result.json") if (rung_dir / "result.json").is_file() else None,
        "metrics": str(rung_dir / "metrics.json") if (rung_dir / "metrics.json").is_file() else None,
        "flow": str(rung_dir / "flow.html") if (rung_dir / "flow.html").is_file() else None,
        "run_review": (
            str(rung_dir / "review-export" / "run-review.html")
            if (rung_dir / "review-export" / "run-review.html").is_file()
            else None
        ),
        "progress": None,
        "trace": None,
        "report": None,
        "auto_hub": None,
        "summary": {},
    }
    runs_dir = rung_dir / ".shiploop-runs"
    if runs_dir.is_dir():
        for child in sorted(runs_dir.iterdir()):
            run_sub = child / "run"
            if (run_sub / "state.md").is_file():
                for key, fname in (("progress", "progress.html"), ("trace", "trace.html"), ("report", "report.html")):
                    if (run_sub / fname).is_file():
                        artifacts[key] = str(run_sub / fname)
                break

    res_data: dict[str, Any] | None = None
    res_path = rung_dir / "result.json"
    if res_path.is_file():
        try:
            res_data = json.loads(res_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            res_data = None

    met_data: dict[str, Any] | None = None
    met_path = rung_dir / "metrics.json"
    if met_path.is_file():
        try:
            met_data = json.loads(met_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            met_data = None

    if res_data is not None:
        qual = res_data.get("quality") or {}
        mut = qual.get("mutation") or {}
        acc = qual.get("acceptance") or {}
        checks = res_data.get("checks") or []
        proc = res_data.get("process") or {}
        lb = res_data.get("left_behind") or qual.get("left_behind") or {}
        per_file = mut.get("per_file") if isinstance(mut.get("per_file"), Mapping) else {}

        loaded_killed = 0
        loaded_sites = 0
        unloaded_files: list[str] = []
        for fpath, fstats in sorted(per_file.items()):
            if not isinstance(fstats, Mapping):
                continue
            sites = int(fstats.get("sites") or 0)
            killed = int(fstats.get("killed") or 0)
            if fstats.get("loaded_by_tests"):
                loaded_sites += sites
                loaded_killed += killed
            elif sites > 0:
                unloaded_files.append(str(fpath))

        loaded_ratio = round(loaded_killed / loaded_sites, 4) if loaded_sites > 0 else None

        turns = met_data.get("turns") if isinstance(met_data, Mapping) else None
        nom = (met_data.get("nomenclature") or {}) if isinstance(met_data, Mapping) else {}
        retired_map = nom.get("retired") if isinstance(nom.get("retired"), Mapping) else None
        retired_count = sum(int(v) for v in retired_map.values()) if retired_map is not None else None
        texts_scanned = nom.get("texts_scanned")

        resolved_case = case_name or res_data.get("case")
        host = res_data.get("host")
        model = res_data.get("model")
        elapsed = proc.get("elapsed_seconds")
        baseline = _match_baseline(baseline_index, resolved_case, host, model)

        delta_elapsed = (
            round(float(elapsed) - float(baseline["elapsed_seconds"]), 1)
            if baseline and isinstance(elapsed, (int, float)) and isinstance(baseline.get("elapsed_seconds"), (int, float))
            else None
        )
        delta_turns = (
            int(turns) - int(baseline["turns"])
            if baseline and isinstance(turns, int) and isinstance(baseline.get("turns"), int)
            else None
        )

        artifacts["summary"] = {
            "pass": bool(res_data.get("pass")),
            "outcome_class": res_data.get("outcome_class"),
            "host": host,
            "model": model,
            "elapsed_seconds": elapsed,
            "resumes": proc.get("resumes"),
            "sessions": len(proc.get("sessions") or []) if isinstance(proc.get("sessions"), list) else None,
            "turns": turns,
            "checks_passed": sum(1 for c in checks if c.get("pass")),
            "checks_total": len(checks),
            "mutation_killed": mut.get("killed"),
            "mutation_sites": mut.get("sites"),
            "mutation_ratio": mut.get("ratio"),
            # The scoring rule the ratio belongs to; ratios of two rules are not compared as saved (SPEC, Comparability).
            "mutation_operator_id": mut.get("operator_id"),
            "loaded_mutation_killed": loaded_killed if loaded_sites > 0 else None,
            "loaded_mutation_sites": loaded_sites if loaded_sites > 0 else None,
            "loaded_mutation_ratio": loaded_ratio,
            "unloaded_mutation_files": unloaded_files,
            "acceptance_passed": len(acc.get("passed") or []) if acc else None,
            "acceptance_total": len(acc.get("ids") or []) if acc else None,
            "left_behind_reaped": len(lb.get("reaped") or []) if isinstance(lb, Mapping) else None,
            "left_behind_survived": len(lb.get("survived") or []) if isinstance(lb, Mapping) else None,
            "retired_terms_count": retired_count,
            "texts_scanned": texts_scanned,
            "baseline_host": baseline.get("host") if baseline else None,
            "baseline_model": baseline.get("model") if baseline else None,
            "baseline_elapsed_seconds": baseline.get("elapsed_seconds") if baseline else None,
            "delta_elapsed_seconds": delta_elapsed,
            "baseline_turns": baseline.get("turns") if baseline else None,
            "delta_turns": delta_turns,
        }

    if verify_auto_hub:
        artifacts["auto_hub"] = verify_rung_auto_hub(rung_dir, res_data)

    return artifacts


def render_summary_html(record: Mapping[str, Any]) -> str:
    """Render a standalone offline/dark glassmorphic HTML report linking every rung and monitor artifact."""
    rungs = list(record.get("rungs", ()))
    overall = "PASS" if record.get("pass") else "FAIL"
    pill_bg = "rgba(52, 211, 153, 0.16)" if record.get("pass") else "rgba(248, 113, 113, 0.16)"
    pill_fg = "#34d399" if record.get("pass") else "#f87171"

    def file_link(label: str, path: str | None) -> str:
        if not path:
            return f"<span class='muted'>{html.escape(label)}</span>"
        return f"<a href='file://{html.escape(path)}'>{html.escape(label)}</a>"

    def pill(text: str, bg: str = "rgba(56, 189, 248, 0.14)", fg: str = "#7dd3fc") -> str:
        return (
            f"<span class='tag' style='background:{bg};color:{fg}'>{html.escape(text)}</span>"
        )

    rows_html = []
    for rung in rungs:
        art = rung.get("artifacts") or {}
        summary = art.get("summary") or {}
        status_label = "SKIP" if rung.get("skipped") else ("PASS" if rung.get("pass") else "FAIL")
        status_color = "#94a3b8" if rung.get("skipped") else ("#34d399" if rung.get("pass") else "#f87171")

        badges: list[str] = []
        if rung.get("role") in ("gate", "hosted"):
            badges.append(pill(str(rung["role"])))
        if rung.get("follows"):
            badges.append(pill(f"follows {rung['follows']}", "rgba(167, 139, 250, 0.15)", "#c4b5fd"))
        if rung.get("resumed"):
            badges.append(pill("resumed", "rgba(52, 211, 153, 0.14)", "#6ee7b7"))
        case_cell = f"<strong>{html.escape(str(rung['case']))}</strong>"
        if badges:
            case_cell += "<div class='sub'>" + " ".join(badges) + "</div>"

        elapsed = summary.get("elapsed_seconds")
        elapsed_str = f"{elapsed:.1f}s" if isinstance(elapsed, (int, float)) else "-"
        delta_e = summary.get("delta_elapsed_seconds")
        if isinstance(delta_e, (int, float)):
            elapsed_str += f" ({delta_e:+.1f}s)"
        turns = summary.get("turns")
        turns_line = ""
        if isinstance(turns, int):
            delta_t = summary.get("delta_turns")
            t_delta = f" ({delta_t:+d})" if isinstance(delta_t, int) else ""
            turns_line = f"<div class='sub'>{turns}t{html.escape(t_delta)}</div>"
        elapsed_cell = f"{html.escape(elapsed_str)}{turns_line}"

        checks_str = (
            f"{summary.get('checks_passed')}/{summary.get('checks_total')}"
            if summary.get("checks_total") is not None else "-"
        )
        acc_str = (
            f"{summary.get('acceptance_passed')}/{summary.get('acceptance_total')}"
            if summary.get("acceptance_total") else "-"
        )

        if summary.get("loaded_mutation_sites"):
            mut_str = (
                f"<strong>{summary.get('loaded_mutation_killed')}/{summary.get('loaded_mutation_sites')} "
                f"({summary.get('loaded_mutation_ratio', 0):.1%})</strong>"
            )
            if (summary.get("mutation_sites") or 0) != summary.get("loaded_mutation_sites"):
                mut_str += (
                    f"<div class='sub'>all {summary.get('mutation_killed')}/{summary.get('mutation_sites')} "
                    f"({summary.get('mutation_ratio', 0):.1%})</div>"
                )
        elif summary.get("mutation_sites"):
            mut_str = f"{summary.get('mutation_killed')}/{summary.get('mutation_sites')} ({summary.get('mutation_ratio', 0):.1%})"
        else:
            mut_str = "-"
        if summary.get("mutation_operator_id"):
            mut_str += f"<div class='sub'>rule {html.escape(str(summary['mutation_operator_id']))}</div>"

        health_parts: list[str] = []
        reaped = summary.get("left_behind_reaped")
        survived = summary.get("left_behind_survived")
        if reaped is not None or survived is not None:
            r_n = reaped or 0
            s_n = survived or 0
            lb_ok = r_n == 0 and s_n == 0
            health_parts.append(pill(f"left_behind {r_n}/{s_n}",
                                     "rgba(52, 211, 153, 0.14)" if lb_ok else "rgba(248, 113, 113, 0.16)",
                                     "#6ee7b7" if lb_ok else "#fca5a5"))
        retired_n = summary.get("retired_terms_count")
        if retired_n is not None:
            ret_ok = retired_n == 0
            health_parts.append(pill(f"retired {retired_n}",
                                     "rgba(52, 211, 153, 0.14)" if ret_ok else "rgba(251, 191, 36, 0.16)",
                                     "#6ee7b7" if ret_ok else "#fcd34d"))
        auto_hub = art.get("auto_hub")
        if isinstance(auto_hub, Mapping) and auto_hub.get("checked"):
            ah_ok = bool(auto_hub.get("pass"))
            health_parts.append(pill("auto-hub PASS" if ah_ok else "auto-hub FAIL",
                                     "rgba(52, 211, 153, 0.14)" if ah_ok else "rgba(248, 113, 113, 0.16)",
                                     "#6ee7b7" if ah_ok else "#fca5a5"))
        health_cell = " ".join(health_parts) if health_parts else "<span class='muted'>-</span>"

        links = " · ".join([
            file_link("progress", art.get("progress")),
            file_link("trace", art.get("trace")),
            file_link("report", art.get("report")),
            file_link("flow", art.get("flow")),
            file_link("run-review", art.get("run_review")),
            file_link("log", rung.get("log")),
        ])
        rows_html.append(
            f"<tr><td>{case_cell}</td>"
            f"<td style='color:{status_color};font-weight:700'>{status_label}</td>"
            f"<td>{elapsed_cell}</td>"
            f"<td>{html.escape(checks_str)}</td>"
            f"<td>{html.escape(acc_str)}</td>"
            f"<td>{mut_str}</td>"
            f"<td>{health_cell}</td>"
            f"<td>{links}</td></tr>"
        )

    hub_line = (
        f"<a href='{html.escape(str(record['hub_url']))}'>{html.escape(str(record['hub_url']))}</a>"
        if record.get("hub_url") else "<span class='muted'>not kept running</span>"
    )
    suite_title = f" · suite <code>{html.escape(str(record['suite']))}</code>" if record.get("suite") else ""
    passed_count = sum(1 for r in rungs if r.get("pass"))
    desc_line = (
        f"<div class='meta' style='margin-top:-10px'>{html.escape(str(record['suite_description']))}</div>"
        if record.get("suite_description") else ""
    )
    resumed_tag = " · <strong>resumed</strong>" if record.get("resumed") else ""
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'/>"
        "<title>ShipLoop E2E Ladder Summary</title>"
        "<style>"
        "body{font-family:-apple-system,BlinkMacSystemFont,Inter,sans-serif;background:#070b14;color:#e2e8f0;padding:24px;}"
        ".card{max-width:1280px;margin:0 auto;background:rgba(15,23,42,.88);border:1px solid rgba(148,163,184,.18);"
        "border-radius:16px;padding:20px;box-shadow:0 18px 40px rgba(0,0,0,.45);}"
        "h1{font-size:1.3rem;margin:0 0 8px 0;display:flex;align-items:center;gap:10px;flex-wrap:wrap;}"
        ".pill{padding:4px 10px;border-radius:999px;font-size:.75rem;font-weight:700;}"
        ".tag{display:inline-block;padding:2px 7px;border-radius:999px;font-size:.7rem;font-weight:600;margin-right:4px;}"
        ".meta{color:#94a3b8;font-size:.82rem;margin-bottom:16px;}"
        ".sub{color:#94a3b8;font-size:.74rem;margin-top:3px;}"
        "table{width:100%;border-collapse:collapse;font-size:.84rem;}"
        "th,td{padding:9px 10px;border-bottom:1px solid rgba(148,163,184,.14);text-align:left;vertical-align:top;}"
        "th{color:#94a3b8;font-size:.72rem;text-transform:uppercase;letter-spacing:.05em;}"
        "code{background:rgba(148,163,184,.14);padding:1px 6px;border-radius:5px;font-size:.85em;}"
        "a{color:#38bdf8;text-decoration:none;} a:hover{text-decoration:underline;} .muted{color:#64748b;}"
        "</style></head><body><div class='card'>"
        f"<h1><span class='pill' style='background:{pill_bg};color:{pill_fg}'>{overall}</span>"
        f"ShipLoop E2E Ladder ({html.escape(str(record.get('source', '')))})</h1>"
        f"<div class='meta'>{passed_count}/{len(rungs)} rungs passed{suite_title}{resumed_tag} · "
        f"Started {html.escape(str(record.get('started_at', '')))} · "
        f"Ended {html.escape(str(record.get('ended_at', '')))} · "
        f"Campaign Hub: {hub_line}</div>"
        f"{desc_line}"
        "<table><thead><tr><th>Case</th><th>Status</th><th>Elapsed / Turns</th><th>Checks</th>"
        "<th>Held-Out</th><th>Mutation (Loaded / All)</th><th>Health</th><th>Artifacts</th></tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody></table></div></body></html>\n"
    )


def _run_rung_subprocess(cmd: list[str], env: Mapping[str, str], log_path: Path, active_holder: dict[str, Any]) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8", errors="replace") as log_file:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", env=dict(env), stdin=subprocess.DEVNULL,
        )
        active_holder["proc"] = proc
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                log_file.write(line)
                log_file.flush()
            return proc.wait()
        finally:
            active_holder["proc"] = None


def _archive_failed_rung(live_root: Path, rung_dir: Path, case: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    dest = live_root / f"{case}.failed-{stamp}"
    suffix = 2
    while dest.exists():
        dest = live_root / f"{case}.failed-{stamp}-{suffix}"
        suffix += 1
    shutil.move(str(rung_dir), str(dest))
    return dest


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--suite", default=None, help="named suite from suites.json (default: release-ladder unless --cases is given)")
    p.add_argument("--cases", default=None, help="ad-hoc comma-separated local E2E cases in order")
    p.add_argument("--list-suites", action="store_true", help="list available suites in suites.json and exit")
    p.add_argument("--include-hosted", action="append", default=[],
                   help="explicitly opt in a hosted-platform case (e.g. cloudybot) after local rungs pass")
    p.add_argument("--source", choices=("checkout", "marketplace"), default="checkout")
    p.add_argument("--output", default=None, help="campaign directory holding live/, logs/, and ladder summary")
    p.add_argument("--baseline", default=None, help="optional baselines.jsonl path passed to each run.py rung")
    p.add_argument("--compare-baseline", default=None,
                   help="baselines.jsonl used read-only for summary deltas (default: pre-existing --baseline or test/shiploop_e2e/baselines.jsonl)")
    p.add_argument("--resume", action="store_true",
                   help="reuse passed rungs under --output/live and re-run from the first incomplete or failed rung")
    hub_group = p.add_mutually_exclusive_group()
    hub_group.add_argument("--verify-auto-hub-gate", dest="verify_auto_hub_gate", action="store_true", default=None,
                           help="run gate rungs without SHIPLOOP_VIEWER_URL to verify standalone auto-Hub lifecycle")
    hub_group.add_argument("--no-verify-auto-hub-gate", dest="verify_auto_hub_gate", action="store_false", default=None,
                           help="send gate rungs through the Campaign Hub like other rungs")
    p.add_argument("--host", default=None)
    p.add_argument("--model", default=None)
    p.add_argument("--effort", default=None)
    p.add_argument("--permission-mode", default=None)
    p.add_argument("--timeout", type=int, default=None)
    p.add_argument("--idle-timeout", type=int, default=None)
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--keep-viewer", action="store_true", help="keep the Campaign Hub running after ladder exits")
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_suites:
        print(format_suites_list())
        return 0
    if not args.output:
        raise SystemExit("--output is required unless --list-suites is used")
    try:
        plan = resolve_suite_plan(
            suite_name=args.suite,
            cases_arg=args.cases,
            include_hosted=args.include_hosted,
            verify_auto_hub_gate=args.verify_auto_hub_gate,
        )
    except ValueError as exc:
        raise SystemExit(str(exc)) from None

    rungs = plan["rungs"]
    campaign = Path(args.output).expanduser().resolve()
    live_root = campaign / "live"
    logs_root = campaign / "logs"
    viewer_state = campaign / ".viewer-state"
    live_root.mkdir(parents=True, exist_ok=True)
    logs_root.mkdir(parents=True, exist_ok=True)
    if not args.resume:
        for rung in rungs:
            case = rung["case"]
            if (live_root / case).exists():
                raise SystemExit(f"rung output already exists: {live_root / case} (pass --resume to continue)")
    if args.source == "marketplace":
        check_marketplace_freshness()

    if args.compare_baseline:
        compare_baseline_path: Path | None = Path(args.compare_baseline).expanduser().resolve()
    elif args.baseline and Path(args.baseline).expanduser().resolve().is_file():
        compare_baseline_path = Path(args.baseline).expanduser().resolve()
    elif DEFAULT_BASELINES.is_file():
        compare_baseline_path = DEFAULT_BASELINES
    else:
        compare_baseline_path = None
    baseline_index = load_baseline_index(compare_baseline_path)

    started_at = utc_now()
    needs_hub = any(not rung["verify_auto_hub"] for rung in rungs)
    hub_url = start_campaign_hub(live_root, viewer_state) if needs_hub else None
    if hub_url:
        print(f"Campaign Hub: {hub_url}/ (monitoring {live_root})", flush=True)
    elif needs_hub:
        print("Campaign Hub unavailable; falling back to per-rung files.", flush=True)

    active_holder: dict[str, Any] = {"proc": None}
    stop_event = threading.Event()
    prev_sigint = signal.getsignal(signal.SIGINT)
    prev_sigterm = signal.getsignal(signal.SIGTERM)

    def _forward_signal(signum: int, _frame: Any) -> None:
        stop_event.set()
        proc = active_holder.get("proc")
        if proc is not None and proc.poll() is None:
            try:
                proc.send_signal(signum)
            except OSError:
                pass

    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, _forward_signal)
        signal.signal(signal.SIGTERM, _forward_signal)

    rungs_out: list[dict[str, Any]] = []
    failed_case: str | None = None
    try:
        baseline = str(Path(args.baseline).expanduser().resolve()) if args.baseline else str(campaign / "baselines.jsonl")
        for rung in rungs:
            case = rung["case"]
            base_row: dict[str, Any] = {
                "case": case,
                "role": rung["role"],
                "follows": rung["follows"],
                "verify_auto_hub": rung["verify_auto_hub"],
            }
            if stop_event.is_set():
                rungs_out.append({**base_row, "pass": False, "skipped": "interrupted by signal"})
                continue
            if failed_case is not None:
                rungs_out.append({**base_row, "pass": False, "skipped": f"earlier rung {failed_case!r} failed"})
                continue

            rung_dir = live_root / case
            log_path = logs_root / f"{case}.log"

            if args.resume and rung_dir.exists():
                existing_art = _collect_rung_artifacts(
                    rung_dir,
                    baseline_index=baseline_index,
                    case_name=case,
                    verify_auto_hub=rung["verify_auto_hub"],
                )
                ah_ok = (not rung["verify_auto_hub"]) or bool((existing_art.get("auto_hub") or {}).get("pass"))
                if (rung_dir / "result.json").is_file() and bool(existing_art["summary"].get("pass")) and ah_ok:
                    print(f"\n=== Ladder rung: {case} (resumed PASS) ===", flush=True)
                    rungs_out.append({
                        **base_row,
                        "returncode": 0,
                        "pass": True,
                        "resumed": True,
                        "output": str(rung_dir),
                        "log": str(log_path) if log_path.is_file() else None,
                        "artifacts": existing_art,
                    })
                    continue
                archived = _archive_failed_rung(live_root, rung_dir, case)
                print(f"\n=== Ladder rung: {case} (archived prior failed dir to {archived.name}) ===", flush=True)

            rung_env = dict(os.environ)
            if rung["verify_auto_hub"]:
                rung_env.pop("SHIPLOOP_VIEWER_URL", None)
            elif hub_url:
                rung_env["SHIPLOOP_VIEWER_URL"] = hub_url

            cmd = [
                sys.executable, "-B", str(RUN_PY),
                "--case", case, "--source", args.source,
                "--output", str(rung_dir), "--baseline", baseline,
            ]
            if rung["follows"]:
                cmd += ["--continue-from", str(live_root / rung["follows"])]
            for flag, val in (
                ("--host", args.host), ("--model", args.model), ("--effort", args.effort),
                ("--permission-mode", args.permission_mode), ("--timeout", args.timeout),
                ("--idle-timeout", args.idle_timeout),
            ):
                if val is not None:
                    cmd += [flag, str(val)]
            if args.quiet:
                cmd.append("--quiet")
            hub_note = "standalone auto-Hub" if rung["verify_auto_hub"] else "Campaign Hub"
            print(f"\n=== Ladder rung: {case} ({args.source}, {hub_note}) ===", flush=True)
            rc = _run_rung_subprocess(cmd, rung_env, log_path, active_holder)
            artifacts = _collect_rung_artifacts(
                rung_dir,
                baseline_index=baseline_index,
                case_name=case,
                verify_auto_hub=rung["verify_auto_hub"],
            )
            ah_ok = (not rung["verify_auto_hub"]) or bool((artifacts.get("auto_hub") or {}).get("pass"))
            passed = (rc == 0) and bool(artifacts["summary"].get("pass")) and ah_ok
            rungs_out.append({
                **base_row,
                "returncode": rc,
                "pass": passed,
                "output": str(rung_dir),
                "log": str(log_path),
                "artifacts": artifacts,
            })
            if not passed:
                failed_case = case
    finally:
        if threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGINT, prev_sigint)
            signal.signal(signal.SIGTERM, prev_sigterm)
        if hub_url and not args.keep_viewer:
            stop_campaign_hub(viewer_state)

    overall_pass = bool(rungs_out) and all(row.get("pass") for row in rungs_out)
    record = {
        "schema": "shiploop-e2e-ladder/v2",
        "suite": plan["suite"],
        "suite_description": plan["description"],
        "source": args.source,
        "resumed": bool(args.resume),
        "compare_baseline": str(compare_baseline_path) if compare_baseline_path else None,
        "started_at": started_at,
        "ended_at": utc_now(),
        "hub_url": hub_url if args.keep_viewer else None,
        "campaign_hub_url": hub_url,
        "pass": overall_pass,
        "rungs": rungs_out,
    }
    (campaign / "ladder-result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    (campaign / "ladder-summary.html").write_text(render_summary_html(record), encoding="utf-8")
    print(f"\nLadder {'PASS' if overall_pass else 'FAIL'}: {campaign / 'ladder-summary.html'}", flush=True)
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
