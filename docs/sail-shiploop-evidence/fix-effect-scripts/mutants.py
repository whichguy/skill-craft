#!/usr/bin/env python3
"""List sampled mutants in a run's run/tests/*-mutation-check.md (and mutation1.md with --all) and classify each:
manifest (package.json etc.), inline-style (line inside <style>...</style> of a markup file, read from the
candidate_tree via `git -C <run>/work show <tree>:<path>`), e2e-script (path has e2e/smoke in a stem or a folder),
or other. Usage: mutants.py RUN_DIR [--all]"""
import glob, json, os, re, subprocess, sys

run = sys.argv[1]
pat = "*-mutation*.md" if "--all" in sys.argv else "*-mutation-check.md"
files = sorted(glob.glob(os.path.join(run, ".shiploop-runs/*/run/tests", pat)))
MANIFESTS = {"package.json", "package-lock.json", "pyproject.toml", "Cargo.toml", "composer.json", "go.mod"}
E2E = re.compile(r"(?:^|[._/-])(?:e2e|smoke)(?:[._/-]|$)")


def blob(tree, path):
    for repo in (os.path.join(run, "work"),):
        r = subprocess.run(["git", "-C", repo, "show", f"{tree}:{path}"], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
    return None


def in_style(text, line):
    lines = text.splitlines()
    inside = False
    for i, l in enumerate(lines, 1):
        low = l.lower()
        opened = re.search(r"<style\b", low)
        closed = "</style>" in low
        if i == line:
            return inside or (opened and not closed) or (opened and closed)
        if opened and not closed:
            inside = True
        elif closed:
            inside = False
    return False


tot = {}
for f in files:
    raw = open(f).read()
    m = re.search(r"```shiploop-state\n(.*?)\n```", raw, re.S)
    st = json.loads(m.group(1))
    tree = st.get("candidate_tree")
    for mu in st.get("mutants", []):
        p, ln = mu["file"], mu["line"]
        base = os.path.basename(p)
        if base in MANIFESTS:
            cls = "manifest"
        elif E2E.search(p):
            cls = "e2e-script"
        elif p.endswith((".html", ".htm", ".vue", ".svelte")):
            t = blob(tree, p)
            cls = "unknown-html" if t is None else ("inline-style" if in_style(t, ln) else "markup-other")
        else:
            cls = "other"
        tot[cls] = tot.get(cls, 0) + 1
        print(f"{os.path.basename(f)}\t{p}:{ln}\t{mu['original']!r}->{mu['replacement']!r}\t{mu['status']}\t{cls}")
print("TOTAL", os.path.basename(run.rstrip('/')), sum(tot.values()), tot)
