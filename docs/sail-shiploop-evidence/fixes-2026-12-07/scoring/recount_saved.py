"""Count each saved build's mutation ratio again under the current rule with quality.recount (read-only)."""
import json
import sys
from pathlib import Path

harness = Path(sys.argv[1]) / "test" / "shiploop_e2e"
sys.path[:0] = [str(harness), str(Path(sys.argv[1]) / "skills" / "shiploop" / "scripts")]
import quality  # noqa: E402

cases = json.loads((harness / "cases.json").read_text())
cases = cases.get("cases", cases)
for run in sys.argv[2:]:
    result = json.loads((Path(run) / "result.json").read_text())
    block = (result.get("quality") or {}).get("mutation")
    if block is None:
        print(f"{Path(run).parent.parent.name}/{Path(run).name}: no mutation block")
        continue
    exclude = cases[result["case"]]["quality"]["mutation"].get("exclude") or []
    got = quality.recount(block, exclude)
    saved = f"{block.get('killed')}/{(block.get('killed') or 0) + (block.get('survived') or 0)} = {block.get('ratio')} ({block.get('operator_id')})"
    if got["observed"]:
        now = f"{got['killed']}/{got['killed'] + got['survived']} = {got['ratio']} ({got['operator_id']}), loaded {got['loaded_ratio']}, left out {got['left_out']}"
    else:
        now = "not counted: " + got["reason"]
    print(f"{Path(run).parent.parent.name}/{Path(run).name}: saved {saved} -> {now}")
