#!/usr/bin/env python3
"""Full tool calls from an Antigravity brain transcript_full.jsonl (events.jsonl truncates commands at ~500 chars).
Usage: tcmds.py RUN_DIR [--tool NAME] [--regex RE]
Finds the main session brain id from events.jsonl ('brain/<uuid>' most cited), reads
home/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript_full.jsonl and prints
<planner step_index>\t<tool>\t<CommandLine or TargetFile/Path> (newlines shown as ' \\n ')."""
import collections, json, re, sys, os

run = sys.argv[1]
args = sys.argv[2:]
tool = None
rx = None
while args:
    a = args.pop(0)
    if a == "--tool":
        tool = args.pop(0)
    elif a == "--regex":
        rx = re.compile(args.pop(0), re.S)
ids = collections.Counter(re.findall(r"brain/([0-9a-f-]{36})", open(os.path.join(run, "events.jsonl")).read()))
bid = ids.most_common(1)[0][0]
tf = os.path.join(run, "home/.gemini/antigravity-cli/brain", bid, ".system_generated/logs/transcript_full.jsonl")
for line in open(tf):
    try:
        st = json.loads(line)
    except Exception:
        continue
    for tc in st.get("tool_calls") or []:
        name = tc.get("name")
        if tool and name != tool:
            continue
        a = tc.get("args") or {}
        text = a.get("CommandLine") or a.get("TargetFile") or a.get("Path") or a.get("AbsolutePath") or json.dumps(a)[:300]
        if rx and not rx.search(text):
            continue
        print(f"{st.get('step_index')}\t{name}\t{text.replace(chr(10), ' \\n ')}")
