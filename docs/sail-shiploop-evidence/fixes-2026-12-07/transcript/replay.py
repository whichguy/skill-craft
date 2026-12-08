"""Run the harness's own keep_transcript on every session of a saved voyage (read-only): the session id comes from the
session's events.jsonl in the run folder, the copy goes to a temporary folder that is deleted at once, and the copy is
compared byte for byte with the file the review found by hand (brain/<session>/.system_generated/logs/transcript_full.jsonl).
Prints names, sizes and yes/no only."""
import filecmp, json, sys, tempfile
from pathlib import Path
worktree, voyage, scratch = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(worktree / "test" / "shiploop_e2e"))
import hosts  # noqa: E402

def session_ids(events):
    found = []
    for line in events.open(errors="replace"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and isinstance(e.get("sessionId"), str) and e["sessionId"] not in found:
            found.append(e["sessionId"])
    return found

def replay(folder, home):
    events = folder / "events.jsonl"
    if not events.is_file():
        return
    ids = session_ids(events)
    translator = hosts.AntigravityHost("agy").translator()
    translator(json.dumps({"event": "init", "conversation_id": ids[0]}).encode())  # what the live stream's init gave it
    hand = home / ".gemini" / "antigravity-cli" / "brain" / ids[0] / ".system_generated" / "logs" / "transcript_full.jsonl"
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        kept = hosts.keep_transcript(translator, {"HOME": str(home)}, Path(tmp))
        copy = Path(kept["host_transcript"]) if kept.get("host_transcript") else None
        same = copy is not None and filecmp.cmp(copy, hand, shallow=False)
        size = copy.stat().st_size if copy else None
        lines = sum(1 for _ in copy.open("rb")) if copy else None
        name = copy.name == f"host-transcript-{ids[0]}.jsonl" if copy else None
    print(f"{folder.relative_to(voyage)}\tids_in_stream={len(ids)}\tbytes={size}\tlines={lines}\tsame_as_hand_found={same}"
          f"\tnamed_by_id={name}\terror={kept.get('host_transcript_error')}")

for run in sorted((voyage / "live").iterdir()):
    replay(run, run / "home")
    for stage in sorted(run.glob("review-*")):
        if stage.is_dir():
            replay(stage, stage / "home")
for stage in sorted(voyage.glob("stages/*/*-fix/*")):
    if stage.is_dir():
        replay(stage, stage / "home")
