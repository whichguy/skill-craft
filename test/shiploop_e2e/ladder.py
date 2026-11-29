#!/usr/bin/env python3
"""Declarative E2E validation ladder runner with a shared multi-run Campaign Hub.

Runs local E2E cases in sequence (e.g. ``battleship`` -> ``checkers``), gating optional
hosted-platform cases behind ``--include-hosted``, launching one shared ``shiploop view
--serve --background`` hub over ``<output>/live`` with ``SHIPLOOP_VIEWER_URL`` forwarded
into isolated child ``run.py`` subprocesses, streaming logs, fast-failing on errors, and
writing ``ladder-result.json`` plus ``ladder-summary.html`` before shutting down the Hub.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
from typing import Any, Mapping, Sequence

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = HERE / "cases.json"
RUN_PY = HERE / "run.py"
CLI = ROOT / "skills" / "shiploop" / "scripts" / "shiploop"
REFRESH_PY = ROOT / "scripts" / "release-refresh.py"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def load_cases() -> dict[str, Any]:
    raw = json.loads(CASES.read_text(encoding="utf-8"))
    return {k: v for k, v in raw.items() if not k.startswith("_") and isinstance(v, dict)}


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
    """Start one detached ShipLoop Hub covering ``live_root`` and return its loopback URL (or None)."""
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
    match = re.search(r"http://127\.0\.0\.1:\d+", done.stdout)
    return match.group(0).rstrip("/") if match else None


def stop_campaign_hub(viewer_state_home: Path) -> bool:
    """Stop the Campaign Hub bound to ``viewer_state_home`` cleanly."""
    env = _viewer_env(os.environ, viewer_state_home)
    done = subprocess.run(
        [sys.executable, "-B", str(CLI), "view", "--stop-server"],
        env=env, capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL,
    )
    return done.returncode == 0


def _collect_rung_artifacts(rung_dir: Path) -> dict[str, Any]:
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
    res_path = rung_dir / "result.json"
    if res_path.is_file():
        try:
            res = json.loads(res_path.read_text(encoding="utf-8"))
            qual = res.get("quality") or {}
            mut = qual.get("mutation") or {}
            acc = qual.get("acceptance") or {}
            checks = res.get("checks") or []
            artifacts["summary"] = {
                "pass": bool(res.get("pass")),
                "outcome_class": res.get("outcome_class"),
                "elapsed_seconds": (res.get("process") or {}).get("elapsed_seconds"),
                "resumes": (res.get("process") or {}).get("resumes"),
                "checks_passed": sum(1 for c in checks if c.get("pass")),
                "checks_total": len(checks),
                "mutation_killed": mut.get("killed"),
                "mutation_sites": mut.get("sites"),
                "mutation_ratio": mut.get("ratio"),
                "acceptance_passed": len(acc.get("passed") or []) if acc else None,
                "acceptance_total": len(acc.get("ids") or []) if acc else None,
            }
        except (OSError, ValueError):
            pass
    return artifacts


def render_summary_html(record: Mapping[str, Any]) -> str:
    """Render a standalone offline/dark glassmorphic HTML report linking every rung and monitor artifact."""
    rungs = record.get("rungs", ())
    overall = "PASS" if record.get("pass") else "FAIL"
    pill_bg = "rgba(52, 211, 153, 0.16)" if record.get("pass") else "rgba(248, 113, 113, 0.16)"
    pill_fg = "#34d399" if record.get("pass") else "#f87171"

    def file_link(label: str, path: str | None) -> str:
        if not path:
            return f"<span class='muted'>{html.escape(label)}</span>"
        return f"<a href='file://{html.escape(path)}'>{html.escape(label)}</a>"

    rows_html = []
    for rung in rungs:
        summary = (rung.get("artifacts") or {}).get("summary") or {}
        art = rung.get("artifacts") or {}
        status_label = "SKIP" if rung.get("skipped") else ("PASS" if rung.get("pass") else "FAIL")
        status_color = "#94a3b8" if rung.get("skipped") else ("#34d399" if rung.get("pass") else "#f87171")
        elapsed = summary.get("elapsed_seconds")
        elapsed_str = f"{elapsed:.1f}s" if isinstance(elapsed, (int, float)) else "-"
        checks_str = (
            f"{summary.get('checks_passed')}/{summary.get('checks_total')}"
            if summary.get("checks_total") is not None else "-"
        )
        if summary.get("mutation_sites"):
            mut_str = f"{summary.get('mutation_killed')}/{summary.get('mutation_sites')} ({summary.get('mutation_ratio', 0):.2%})"
        else:
            mut_str = "-"
        if summary.get("acceptance_total"):
            acc_str = f"{summary.get('acceptance_passed')}/{summary.get('acceptance_total')}"
        else:
            acc_str = "-"
        links = " · ".join([
            file_link("progress", art.get("progress")),
            file_link("trace", art.get("trace")),
            file_link("report", art.get("report")),
            file_link("flow", art.get("flow")),
            file_link("run-review", art.get("run_review")),
            file_link("log", rung.get("log")),
        ])
        rows_html.append(
            f"<tr><td><strong>{html.escape(str(rung['case']))}</strong></td>"
            f"<td style='color:{status_color};font-weight:700'>{status_label}</td>"
            f"<td>{html.escape(elapsed_str)}</td>"
            f"<td>{html.escape(checks_str)}</td>"
            f"<td>{html.escape(acc_str)}</td>"
            f"<td>{html.escape(mut_str)}</td>"
            f"<td>{links}</td></tr>"
        )
    hub_line = (
        f"<a href='{html.escape(str(record['hub_url']))}'>{html.escape(str(record['hub_url']))}</a>"
        if record.get("hub_url") else "<span class='muted'>not started</span>"
    )
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'/>"
        "<title>ShipLoop E2E Ladder Summary</title>"
        "<style>"
        "body{font-family:-apple-system,BlinkMacSystemFont,Inter,sans-serif;background:#070b14;color:#e2e8f0;padding:24px;}"
        ".card{max-width:1100px;margin:0 auto;background:rgba(15,23,42,.88);border:1px solid rgba(148,163,184,.18);"
        "border-radius:16px;padding:20px;box-shadow:0 18px 40px rgba(0,0,0,.45);}"
        "h1{font-size:1.3rem;margin:0 0 8px 0;display:flex;align-items:center;gap:10px;}"
        ".pill{padding:4px 10px;border-radius:999px;font-size:.75rem;font-weight:700;}"
        ".meta{color:#94a3b8;font-size:.82rem;margin-bottom:16px;}"
        "table{width:100%;border-collapse:collapse;font-size:.84rem;}"
        "th,td{padding:9px 10px;border-bottom:1px solid rgba(148,163,184,.14);text-align:left;}"
        "th{color:#94a3b8;font-size:.72rem;text-transform:uppercase;letter-spacing:.05em;}"
        "a{color:#38bdf8;text-decoration:none;} a:hover{text-decoration:underline;} .muted{color:#64748b;}"
        "</style></head><body><div class='card'>"
        f"<h1><span class='pill' style='background:{pill_bg};color:{pill_fg}'>{overall}</span>"
        f"ShipLoop E2E Ladder ({html.escape(str(record.get('source', '')))})</h1>"
        f"<div class='meta'>Started {html.escape(str(record.get('started_at', '')))} · "
        f"Ended {html.escape(str(record.get('ended_at', '')))} · "
        f"Campaign Hub: {hub_line}</div>"
        "<table><thead><tr><th>Case</th><th>Status</th><th>Elapsed</th><th>Prompt Checks</th>"
        "<th>Held-Out</th><th>Mutation</th><th>Artifacts</th></tr></thead>"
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


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases", default="battleship,checkers", help="comma-separated local E2E cases in order")
    p.add_argument("--include-hosted", action="append", default=[],
                   help="explicitly opt in a hosted-platform case (e.g. cloudybot) after local rungs pass")
    p.add_argument("--source", choices=("checkout", "marketplace"), default="checkout")
    p.add_argument("--output", required=True, help="campaign directory holding live/, logs/, and ladder summary")
    p.add_argument("--baseline", default=None, help="optional baselines.jsonl path passed to each run.py rung")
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
    cases = resolve_ladder(args.cases, args.include_hosted)
    campaign = Path(args.output).expanduser().resolve()
    live_root = campaign / "live"
    logs_root = campaign / "logs"
    viewer_state = campaign / ".viewer-state"
    live_root.mkdir(parents=True, exist_ok=True)
    logs_root.mkdir(parents=True, exist_ok=True)
    for case in cases:
        if (live_root / case).exists():
            raise SystemExit(f"rung output already exists: {live_root / case}")
    if args.source == "marketplace":
        check_marketplace_freshness()

    started_at = utc_now()
    hub_url = start_campaign_hub(live_root, viewer_state)
    if hub_url:
        print(f"Campaign Hub: {hub_url}/ (monitoring {live_root})", flush=True)
    else:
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
        child_env = dict(os.environ)
        if hub_url:
            child_env["SHIPLOOP_VIEWER_URL"] = hub_url
        baseline = str(Path(args.baseline).expanduser().resolve()) if args.baseline else str(campaign / "baselines.jsonl")
        for case in cases:
            if stop_event.is_set():
                rungs_out.append({"case": case, "pass": False, "skipped": "interrupted by signal"})
                continue
            if failed_case is not None:
                rungs_out.append({"case": case, "pass": False, "skipped": f"earlier rung {failed_case!r} failed"})
                continue
            rung_dir = live_root / case
            log_path = logs_root / f"{case}.log"
            cmd = [
                sys.executable, "-B", str(RUN_PY),
                "--case", case, "--source", args.source,
                "--output", str(rung_dir), "--baseline", baseline,
            ]
            for flag, val in (
                ("--host", args.host), ("--model", args.model), ("--effort", args.effort),
                ("--permission-mode", args.permission_mode), ("--timeout", args.timeout),
                ("--idle-timeout", args.idle_timeout),
            ):
                if val is not None:
                    cmd += [flag, str(val)]
            if args.quiet:
                cmd.append("--quiet")
            print(f"\n=== Ladder rung: {case} ({args.source}) ===", flush=True)
            rc = _run_rung_subprocess(cmd, child_env, log_path, active_holder)
            artifacts = _collect_rung_artifacts(rung_dir)
            passed = (rc == 0) and bool(artifacts["summary"].get("pass"))
            rungs_out.append({
                "case": case,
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
        "schema": "shiploop-e2e-ladder/v1",
        "source": args.source,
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
