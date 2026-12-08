"""Part B edits to score_s1.py: score trials named in trial-paths.tsv (folders end in /t), write score.json under
scoring/s1/<trial>/ instead of into the trial folder, and record the source line of each catching failure."""
p = "/private/tmp/claude-501/s/574173668006/scratchpad/prodlook/score_s1.py"
t = open(p, encoding="utf-8").read()
edits = [
    ("def score(tdir):\n    tdir = os.path.abspath(tdir)\n    name = os.path.basename(tdir)\n",
     "def score(tdir, name=None):\n    tdir = os.path.abspath(tdir)\n    name = name or os.path.basename(tdir)\n"),
    ('''        rec["caught_by"] = [{"command": r["command"], "first_failing_test": r["runs"][0]["first_failing_test"],
                             "first_failing_subtest": r["runs"][0]["first_failing_subtest"],
                             "first_error": r["runs"][0]["first_error"],
                             "location": r["runs"][0]["first_location_in_tree"]} for r in catching]''',
     '''        rec["caught_by"] = [{"command": r["command"], "first_failing_test": r["runs"][0]["first_failing_test"],
                             "first_failing_subtest": r["runs"][0]["first_failing_subtest"],
                             "first_error": r["runs"][0]["first_error"],
                             "location": r["runs"][0]["first_location_in_tree"],
                             "line": source_line(copy, r["runs"][0]["first_location_in_tree"])} for r in catching]'''),
    ('''    jdump(out, os.path.join(tdir, "score.json"))''',
     '''    jdump(out, os.path.join(base_dir, "score.json"))'''),
    ('''def score(tdir, name=None):''',
     '''def source_line(copy, loc):
    m = re.match(r"(.+?):(\\d+)", loc or "")
    if not m:
        return None
    try:
        return open(os.path.join(copy, m.group(1)), encoding="utf-8").read().splitlines()[int(m.group(2)) - 1].strip()[:200]
    except (OSError, IndexError, UnicodeDecodeError):
        return None


def score(tdir, name=None):'''),
    ('''        p = os.path.join(S1, t, "score.json")
''',
     '''        p = os.path.join(SCORING, t, "score.json")
        if not os.path.exists(p):
            p = os.path.join(S1, t, "score.json")
'''),
    ('''    elif len(sys.argv) == 2 and sys.argv[1] == "table":''',
     '''    elif len(sys.argv) == 3 and sys.argv[1] == "score-tsv":
        for line in open(sys.argv[2], encoding="utf-8"):
            parts = line.rstrip("\\n").split("\\t")
            if len(parts) == 3 and parts[0] == "s1":
                score(parts[2], name=parts[1])
    elif len(sys.argv) == 2 and sys.argv[1] == "table":'''),
]
for old, new in edits:
    assert t.count(old) == 1, old
    t = t.replace(old, new)
open(p, "w", encoding="utf-8").write(t)
print("patched")
