#!/usr/bin/env python3
"""Recount of the headline numbers of the 2026-12-06 review. Read-only.

Run from a skill-craft checkout:  python3 -B docs/sail-shiploop-evidence/review-2026-12-06/recount.py
Reads test/shiploop_e2e/baselines.jsonl of that checkout and, when they exist, the voyage folders under
~/e2e-runs (outside the repository). Output of the run on 2026-12-06 is recount.txt beside this file.
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import statistics
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RUNS = Path(os.path.expanduser("~/e2e-runs"))
LIVE = RUNS / "sail-first2-20261206-2110"


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def wall(row: dict) -> float | None:
    start, end = row.get("started"), row.get("ended")
    if isinstance(start, (int, float)) and isinstance(end, (int, float)):
        return (end - start) / 60
    return None


def day(row: dict) -> str:
    return datetime.date.fromtimestamp(row["started"]).isoformat()


def halves(values: list[float]) -> tuple[float, float]:
    half = len(values) // 2
    return statistics.median(values[:half]), statistics.median(values[half:])


def baseline_trends() -> None:
    print("== 1. repo baselines: same case, same model, earlier half against later half (medians) ==")
    data = rows(REPO / "test/shiploop_e2e/baselines.jsonl")
    timed = [r for r in data if wall(r)]
    print(f"rows {len(data)}, with start and end {len(timed)}, newest {max(day(r) for r in timed)}")
    for case, host, model in (("hello", "claude", "sonnet"), ("hello", "codex", "terra"),
                              ("battleship", "claude", "sonnet")):
        group = sorted((r for r in timed if r.get("case") == case and r.get("host") == host
                        and model in str(r.get("model"))), key=lambda r: r["started"])
        minutes = [wall(r) for r in group]
        turns = [r.get("turns") or 0 for r in group]
        m1, m2 = halves(minutes)
        t1, t2 = halves(turns)
        print(f"{case} / {host} / {model}: {len(group)} runs, {sum(1 for r in group if r.get('pass'))} pass, "
              f"minutes {m1:.1f} -> {m2:.1f}, turns {t1:.0f} -> {t2:.0f}, ShipLoop "
              f"{group[0].get('shiploop_version')} -> {group[-1].get('shiploop_version')}, {day(group[0])} to {day(group[-1])}")
    print("rows whose ShipLoop version starts with 2.:")
    for r in timed:
        if str(r.get("shiploop_version", "")).startswith("2."):
            print(f"  {day(r)} {r.get('case')} {r.get('host')} {r.get('model')} {r.get('shiploop_version')} "
                  f"pass {r.get('pass')} {wall(r):.1f} min, {r.get('turns')} turns, cut outputs {r.get('truncated_outputs')}")


def voyage_rows() -> None:
    print("\n== 2. voyage runs (Antigravity Orchestrator Neon), from each voyage folder's baselines.jsonl ==")
    for path in sorted(glob.glob(str(RUNS / "sail-*/baselines.jsonl"))):
        for r in rows(Path(path)):
            print(f"{Path(path).parent.name} {r.get('case')} ShipLoop {r.get('shiploop_version')} pass {r.get('pass')} "
                  f"{r.get('checks_passed')}/{r.get('checks')} checks, {wall(r):.1f} min, {r.get('turns')} turns, "
                  f"cut outputs {r.get('truncated_outputs')}")


def live_hello() -> None:
    print("\n== 3. the live voyage's hello run (cycle 1) ==")
    hello = [r for r in rows(LIVE / "baselines.jsonl") if r.get("case") == "hello"][-1]
    total = sum(s.get("seconds") or 0 for s in hello["stages"])
    print(f"{len(hello['stages'])} stages, {total / 60:.1f} min in stages, {hello.get('turns')} turns")
    for s in hello["stages"]:
        seconds = s.get("seconds") or 0
        print(f"  {s.get('stage') or s.get('name'):22s} {seconds / 60:5.1f} min {100 * seconds / total:4.0f}%  turns {s.get('turns')}")
    for trace in glob.glob(str(LIVE / "live/hello-c1/.shiploop-runs/*/run/trace.jsonl")):
        count = chars = printed = 0
        for line in Path(trace).read_text().splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("kind") == "packet":
                count += 1
                chars += event.get("chars") or 0
                printed += event.get("printed") or 0
        print(f"packets {count}, characters in packet files {chars}, characters printed to the model {printed}")


def verdict_against_triage() -> None:
    print("\n== 4. the live voyage, hello cycle 1: the judge's verdict against what triage did ==")
    verdict = json.loads((LIVE / "live/hello-c1/review-judge-c1-a2/verdict.json").read_text())
    for item in verdict["assessments"]:
        print(f"judge: {item['id']}: status {item['status']}, disposition {item['disposition']}")
    state = json.loads((LIVE / "voyage-state.json").read_text())
    attempt = state["rungs"][0]["attempts"][0]
    triage = attempt["triage"]
    print(f"triage action {triage['action']}; trivial (fixed now): {[i['id'] for i in triage['trivial']]}; "
          f"deferred_minor: {[i['id'] for i in triage['deferred_minor']]}; "
          f"owner_challenges: {[i['id'] for i in triage['owner_challenges']]}")
    print(f"state file: updated_at {state['updated_at']}, attempt fix {attempt['fix']}, total_fixes {state['total_fixes']}, "
          f"rung statuses {[r['status'] for r in state['rungs']]}")
    fix = subprocess.run(["git", "-C", str(REPO), "log", "--format=%H %cI %s", "501efcdd8..sail/sail-first2-20261206-2110"],
                         check=False, capture_output=True, text=True).stdout.strip()
    print(f"commits on the voyage branch after the cycle's journal commit:\n  {fix}")


def main() -> None:
    print(f"recount run {datetime.datetime.now().astimezone().isoformat(timespec='seconds')}, checkout {REPO}")
    baseline_trends()
    if RUNS.exists():
        voyage_rows()
    if LIVE.exists():
        live_hello()
        verdict_against_triage()


if __name__ == "__main__":
    main()
