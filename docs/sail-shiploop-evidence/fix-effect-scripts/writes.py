#!/usr/bin/env python3
"""Print write_file/edit_file paths from events.jsonl: <events line>\t<tool>\t<path>. Optional regex on path."""
import json, re, sys

path = sys.argv[1]
pat = re.compile(sys.argv[2]) if len(sys.argv) > 2 else None
with open(path) as fh:
    for n, line in enumerate(fh, 1):
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("type") != "tool_call" or ev.get("toolName") not in ("write_file", "edit_file"):
            continue
        p = (ev.get("rawInput") or {}).get("Path", "")
        if pat and not pat.search(p):
            continue
        print(f"{n}\t{ev['toolName']}\t{p}")
