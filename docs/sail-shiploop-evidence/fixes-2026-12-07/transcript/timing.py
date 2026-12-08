"""For each session of a saved voyage: was its transcript complete when the harness closed the session's event stream?
Prints the transcript's modification time minus events.jsonl's, in seconds (negative or ~0: written before the session ended)."""
import json, sys
from pathlib import Path
voyage = Path(sys.argv[1])
TAIL = Path(".system_generated") / "logs" / "transcript_full.jsonl"

def sid(events):
    for line in events.open(errors="replace"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and isinstance(e.get("sessionId"), str):
            return e["sessionId"]

def show(folder, home):
    ev = folder / "events.jsonl"
    if not ev.is_file():
        return
    s = sid(ev)
    t = home / ".gemini" / "antigravity-cli" / "brain" / s / TAIL
    if t.is_file():
        print(f"{folder.relative_to(voyage)}\ttranscript_mtime - events_mtime = {t.stat().st_mtime - ev.stat().st_mtime:+.1f} s")

for run in sorted((voyage / "live").iterdir()):
    show(run, run / "home")
    for st in sorted(run.glob("review-*")):
        if st.is_dir():
            show(st, st / "home")
for st in sorted(voyage.glob("stages/*/*-fix/*")):
    if st.is_dir():
        show(st, st / "home")
