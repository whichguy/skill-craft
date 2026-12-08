"""B3: the dossier's count of stages done twice, and its classes of cut commands, on saved records.

Usage: python3 -I b3_dossier.py <out_json> <after_export> <before_export> <label=cycle_folder> [...]

Each <cycle_folder> holds run/trace.jsonl (a copy of the ShipLoop run's trace) and out/events.jsonl (a copy of the
host events). The script counts, from the trace's own rows, how many times each (work item, stage) was accepted by a
successful `complete` command, then calls ``_rework_loops`` of the "after" export's dossier on the same folder, and
``_classify_truncations`` of both exports on the events.
"""

import importlib
import json
import sys
from pathlib import Path


def own_count(trace: Path) -> dict:
    accepted: dict[str, int] = {}
    stage_before: dict[str, int] = {}
    complete_ok = 0
    stage_types: dict[str, int] = {}
    keys_seen: set[str] = set()
    for raw in trace.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("verb") != "complete":
            continue
        keys_seen |= set(row)
        stage_types[type(row.get("stage")).__name__] = stage_types.get(type(row.get("stage")).__name__, 0) + 1
        if row.get("exit") != 0:
            continue
        complete_ok += 1
        for entry in row.get("accepted") or []:
            key = f"{entry.get('item') or 'outer'}/{entry.get('stage')}"
            accepted[key] = accepted.get(key, 0) + 1
        stage = row.get("stage")
        if isinstance(stage, list) and stage:
            stage_before[str(stage[0])] = stage_before.get(str(stage[0]), 0) + 1
    return {
        "complete_rows_exit0": complete_ok,
        "stage_field_types": stage_types,
        "complete_row_keys": sorted(keys_seen),
        "accepted_more_than_once": {k: v for k, v in sorted(accepted.items()) if v > 1},
        "accepted_entries_total": sum(accepted.values()),
        "stage_before_more_than_once": {k: v for k, v in sorted(stage_before.items()) if v > 1},
    }


def load_dossier(root: Path, tag: str):
    saved_path = list(sys.path)
    before = set(sys.modules)
    sys.path.insert(0, str(root / "test"))
    module = importlib.import_module("shiploop_e2e.sail_lib.dossier")
    sys.path[:] = saved_path
    loaded = {name: sys.modules[name] for name in set(sys.modules) - before}
    for name in loaded:
        del sys.modules[name]
    return module


def main() -> None:
    out = Path(sys.argv[1])
    after = load_dossier(Path(sys.argv[2]), "after")
    before = load_dossier(Path(sys.argv[3]), "before")
    report = {}
    for arg in sys.argv[4:]:
        label, folder = arg.split("=", 1)
        folder = Path(folder)
        mine = own_count(folder / "run" / "trace.jsonl")
        rework_after = after._rework_loops(folder / "run")
        rework_before = before._rework_loops(folder / "run")
        trunc_after = after._classify_truncations(folder / "out")
        trunc_before = before._classify_truncations(folder / "out")
        report[label] = {
            "own_count": mine,
            "rework_loops_after": rework_after,
            "rework_loops_before": rework_before,
            "truncations_before": {"total": trunc_before[0], "classes": trunc_before[1], "samples": trunc_before[2]},
            "truncations_after": {"total": trunc_after[0], "classes": trunc_after[1], "samples": trunc_after[2]},
        }
        print(f"== {label}: own count accepted>1 {mine['accepted_more_than_once']} "
              f"(stage-before>1 {mine['stage_before_more_than_once']}); "
              f"_rework_loops after={len(rework_after)} before={len(rework_before)}")
        print(f"   truncations before {trunc_before[0]} {trunc_before[1]} | after {trunc_after[0]} {trunc_after[1]}")
    out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
