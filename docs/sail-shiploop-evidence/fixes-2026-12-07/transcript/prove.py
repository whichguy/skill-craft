"""For every host session of a saved voyage, find its transcript by the session id its own events.jsonl carries, and check
independently that it is that session's: the prompt the harness sent is inside the transcript's USER_INPUT step, and the first
usage row of events.jsonl equals the first PLANNER_RESPONSE's tokens. Prints names, ids, sizes and yes/no only."""
import json, sys
from pathlib import Path

voyage = Path(sys.argv[1])
TAIL = Path(".system_generated") / "logs" / "transcript_full.jsonl"


def ids(events: Path) -> list:
    found = []
    for line in events.open(errors="replace"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and isinstance(e.get("sessionId"), str) and e["sessionId"] not in found:
            found.append(e["sessionId"])
    return found


def first_usage(events: Path):
    for line in events.open(errors="replace"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("type") == "usage":
            u = e["usage"]
            return (u.get("input_tokens"), u.get("output_tokens"))
    return None


def check(folder: Path, home: Path, prompt: Path):
    events = folder / "events.jsonl"
    if not events.is_file():
        return
    sids = ids(events)
    for sid in sids:
        path = home / ".gemini" / "antigravity-cli" / "brain" / sid / TAIL
        if not path.is_file():
            print(f"{folder.relative_to(voyage)}\tsid={sid}\tMISSING")
            continue
        size = path.stat().st_size
        lines, user, planner = 0, None, None
        for raw in path.open(errors="replace"):
            lines += 1
            step = json.loads(raw)
            if user is None and step.get("type") == "USER_INPUT":
                user = step.get("content") or ""
            if planner is None and step.get("type") == "PLANNER_RESPONSE":
                planner = (step.get("input_tokens"), step.get("output_tokens"))
        sent = prompt.read_text(errors="replace").strip() if prompt.is_file() else None
        prompt_in = None if sent is None else (sent in (user or ""))
        # A long prompt may be cut by the host in the USER_INPUT step: then compare its first 400 characters.
        head_in = None if sent is None else (sent[:400] in (user or ""))
        usage_eq = first_usage(events) == planner
        print(f"{folder.relative_to(voyage)}\tsid={sid}\tbytes={size}\tlines={lines}\tprompt_in={prompt_in}\tprompt_head_in={head_in}"
              f"\tfirst_usage_eq={usage_eq}")


for run in sorted((voyage / "live").iterdir()):
    check(run, run / "home", run / "prompt.txt")
    for stage in sorted(run.glob("review-*")):
        if stage.is_dir() and (stage / "events.jsonl").is_file():
            check(stage, stage / "home", stage / "prompt.txt")
for stage in sorted(voyage.glob("stages/*/*-fix/*")):
    if (stage / "events.jsonl").is_file():
        check(stage, stage / "home", stage / "prompt.txt")
