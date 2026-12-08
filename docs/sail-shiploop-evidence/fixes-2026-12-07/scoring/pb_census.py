import json, sys
from pathlib import Path
rows = []
for line in Path(sys.argv[1]).read_text().splitlines():
    p = Path(line)
    try:
        data = json.loads(p.read_text())
    except Exception as exc:
        print("unreadable", p, exc); continue
    pb = data.get("planning_boundary")
    if not isinstance(pb, dict):
        # metrics.json may nest
        pb = (data.get("planning_boundary") if isinstance(data, dict) else None)
    out = p.parent
    inv = {}
    try:
        inv = json.loads((out / "invocation.json").read_text())
    except Exception:
        pass
    plugin = (inv.get("plugin") or {}).get("path")
    cli = (pb or {}).get("sources", {}).get("cli")
    runtime = None
    exists_now = None
    if cli:
        runtime = Path(cli).parents[2] / "improve/runtime/until-loop/scripts/until_loop_ephemeral.py"
        exists_now = runtime.is_file()
    kinds = [c.get("kind") for c in (pb or {}).get("corrections") or []]
    reasons = (pb or {}).get("reasons") or []
    child_reason = any("bound Until Loop completion" in r for r in reasons)
    rows.append((str(p), (pb or {}).get("status"), inv.get("kind"), inv.get("host"), plugin, cli, exists_now, kinds, child_reason))
for r in rows:
    print(r[1], r[2], r[3], "runtime_now=", r[6], "kinds=", r[7], "child_unproved=", r[8], "\n   ", r[0], "\n    cli=", r[5])
