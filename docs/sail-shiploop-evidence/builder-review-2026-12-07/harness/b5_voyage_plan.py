"""B5: the voyage plan with and without the auto-hub option, from the "before" and "after" exports.

Usage: python3 -I b5_voyage_plan.py <before_export> <after_export>

Calls sail_lib.voyages.resolve_voyage_plan only (it reads the catalogs; it starts nothing).
"""

import importlib
import json
import sys
from pathlib import Path

CALLS = [
    {"cases_arg": "hello,battleship", "verify_auto_hub_gate": True},
    {"cases_arg": "hello,battleship", "verify_auto_hub_gate": None},
    {"voyage_name": "voyage", "verify_auto_hub_gate": None},
]


def load(root: Path):
    saved = list(sys.path)
    before = set(sys.modules)
    sys.path.insert(0, str(root / "test"))
    module = importlib.import_module("shiploop_e2e.sail_lib.voyages")
    sys.path[:] = saved
    for name in set(sys.modules) - before:
        del sys.modules[name]
    return module


def main() -> None:
    out = {}
    for tag, root in (("before", Path(sys.argv[1])), ("after", Path(sys.argv[2]))):
        module = load(root)
        for call in CALLS:
            plan = module.resolve_voyage_plan(**call)
            key = json.dumps(call, sort_keys=True)
            out.setdefault(key, {})[tag] = {
                "verify_auto_hub_gate": plan["verify_auto_hub_gate"],
                "rungs": [(r["case"], r["role"], r["verify_auto_hub"]) for r in plan["rungs"]],
            }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
