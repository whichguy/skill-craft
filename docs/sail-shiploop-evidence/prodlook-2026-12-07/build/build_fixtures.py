"""Build the side-test fixtures S1, S2 and S3 under ROOT (the folder above this file's folder).

Run: python3 -B -I build_fixtures.py   (refuses to overwrite an existing s1/, s2/ or s3/)
Reads only: the clean published checkout (e2e-base-0f342c) and the saved build battleship-c3 (read-only).
"""

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import io

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PUB = "/Users/dadleet/src/skill-craft/.claude/worktrees/e2e-base-0f342c"
SCRIPTS = os.path.join(PUB, "skills/shiploop/scripts")
GUIDE_UI = os.path.join(PUB, "skills/shiploop/references/platforms/ui.md")
GUIDE_REQ = os.path.join(PUB, "skills/shiploop/references/requirements-definition.md")
GUIDE_PLAN_RECORD = os.path.join(PUB, "skills/shiploop/references/plan-record.md")
CASES = os.path.join(PUB, "test/shiploop_e2e/cases.json")
BUILD = "/Users/dadleet/e2e-runs/sail-first2-20261206-2110/live/battleship-c3"
SAVED_WORK = os.path.join(BUILD, "work")
STAGE_START = "a53e7a9"  # last commit before the system-test-author stage (W2/S1); used only to restore hand-off rows
RULE = "=" * 78

# ---------------------------------------------------------------- published texts (import, no line cutting)


def load_texts():
    code = (
        "import json, sys\n"
        f"sys.path.insert(0, {SCRIPTS!r})\n"
        "import shiploop_prompts as m\n"
        "print(json.dumps({'sta': m.DUTIES['system-test-author'], 'sta_duty': m.duty('system-test-author'),\n"
        "  'spec': m.DUTIES['spec'], 'spec_duty': m.duty('spec'), 'plan_ui': m._PLAN_RECORD_INTERACTIONS,\n"
        "  'plan_ui_stages': [s for s in m.STAGES if m._PLAN_RECORD_INTERACTIONS in m.duty(s)]}))\n"
    )
    out = subprocess.run([sys.executable, "-B", "-I", "-c", code], check=True, capture_output=True, text=True,
                         cwd=HERE).stdout
    return json.loads(out)


def norm(text):
    return " ".join(text.split())


def once(text, old, new):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, found {n}: {old[:80]!r}")
    return text.replace(old, new)


def wrap(sentence, indent, width=117):
    words, lines, cur = sentence.split(), [], indent
    for w in words:
        if len(cur) + len(w) + (0 if cur == indent else 1) > width and cur != indent:
            lines.append(cur)
            cur = indent + w
        else:
            cur = cur + ("" if cur == indent else " ") + w
    lines.append(cur)
    return "\n".join(lines)


def read_candidate():
    text = open(os.path.join(ROOT, "CANDIDATE-TEXT.md"), encoding="utf-8").read()
    e1 =text[text.index("## E1."):text.index("## E2.")]
    e3 = text[text.index("## E3."):text.index("## E4.")]
    e5 = text[text.index("## E5."):]
    lines = lambda block: [ln.strip() for ln in block.splitlines()]
    l1, l3, l5 = lines(e1), lines(e3), lines(e5)
    return {
        "E1_old": l1[l1.index("OLD fragment (one occurrence; line breaks and indentation in the source are free):") + 1],
        "E1_new": l1[l1.index("NEW fragment:") + 1],
        "E3a_anchor": l3[l3.index("(a) duty 2: directly after the sentence") + 1],
        "E3a_new": l3[l3.index("(a) duty 2: directly after the sentence") + 3],
        "E3b_anchor": l3[l3.index("(b) duty 5: directly after the sentence") + 1],
        "E3b_new": l3[l3.index("(b) duty 5: directly after the sentence") + 3],
        "E5_old": " ".join(l5[l5.index("OLD fragment:") + 1:l5.index("NEW fragment:")]),
        "E5_new": l5[l5.index("NEW fragment:") + 1],
    }


def unified(a, b, name_a, name_b):
    import difflib
    return "".join(difflib.unified_diff(a.splitlines(True), b.splitlines(True), name_a, name_b))


def battleship_request():
    cases = json.load(open(CASES, encoding="utf-8"))
    return cases["battleship"]["prompt"]


def assign_arms():
    arms = ["control"] * 3 + ["candidate"] * 3
    for i in range(len(arms) - 1, 0, -1):  # Fisher-Yates with a CSPRNG
        j = secrets.randbelow(i + 1)
        arms[i], arms[j] = arms[j], arms[i]
    return {f"t{n + 1}": arm for n, arm in enumerate(arms)}


# ---------------------------------------------------------------- S1 packet


def s1_packets(texts, cand):
    control = texts["sta"]
    if control != texts["sta_duty"]:
        raise SystemExit("system-test-author: DUTIES entry and duty() differ")
    a_anchor = cand["E3a_anchor"]
    b_anchor = cand["E3b_anchor"]
    # (a): the anchor sentence ends "...its due stage\n   (item 7)." in the source.
    old_a = "or an open item with its due stage\n   (item 7). On a follow-on run, author"
    new_a = ("or an open item with its due stage\n   (item 7).\n" + wrap(cand["E3a_new"], "   ")
             + "\n   On a follow-on run, author")
    old_b = "Run each system command once now and confirm its discovery and rerun work. A command that cannot pass here is\n"
    new_b = ("Run each system command once now and confirm its discovery and rerun work.\n" + wrap(cand["E3b_new"], "   ")
             + "\n   A command that cannot pass here is\n")
    candidate = once(once(control, old_a, new_a), old_b, new_b)
    expect = norm(control).replace(norm(a_anchor), norm(a_anchor) + " " + norm(cand["E3a_new"]), 1)
    expect = expect.replace(norm(b_anchor), norm(b_anchor) + " " + norm(cand["E3b_new"]), 1)
    if norm(candidate) != expect or norm(control).count(norm(a_anchor)) != 1 or norm(control).count(norm(b_anchor)) != 1:
        raise SystemExit("S1 candidate packet does not equal control + E3 (a) and (b) word for word")
    return control, candidate


# ---------------------------------------------------------------- S1 scrub

# Each operation: (file, HEAD line number, expected HEAD line text, action, replacement or None).
# Lines the stage or later stages wrote are removed. Lines that existed before the stage (the hand-off it read)
# keep their words, minus the mention; the R-/NFR- rows get back the wording they had when the stage began.


def scrub_ops(head_lines, start_lines):
    arch = head_lines["docs/shiploop/architecture.md"]
    env = head_lines["docs/shiploop/environment.md"]
    env0 = start_lines["docs/shiploop/environment.md"]
    ops = []

    def rm(f, n):
        ops.append((f, n, head_lines[f][n - 1], "removed", None))

    def rep(f, n, new):
        ops.append((f, n, head_lines[f][n - 1], "replaced", new))

    A = "docs/shiploop/architecture.md"
    E = "docs/shiploop/environment.md"
    rm(A, 15)
    rm(A, 16)
    rep(A, 50, arch[49].replace("(`scripts/browser-check.js` using Chrome CDP", "(Chrome CDP"))
    rep(A, 65, arch[64].replace("placing `scripts/browser-check.js` outside", "placing the opt-in Chrome check outside"))
    for n in range(47, 56):   # ### Opt-in headless Chrome browser UI check ... ``` + blank
        rm(E, n)
    for n in range(56, 65):   # ### Live HTTP process end-to-end check ... ``` + blank
        rm(E, n)
    for n in (68, 74, 75, 76):  # Consumer startup: the lines naming the system scripts or ST-2
        rm(E, n)
    for n in range(106, 111):  # Integrated outer system-test plan + blank
        rm(E, n)
    for n in (115, 116, 117):  # release-verify steps naming the system scripts
        rm(E, n)
    # R-/NFR- rows: restore the wording at stage start (same requirement and plan, status "due at system-test").
    start_rows = {ln.split("**")[1].split(" ")[0]: ln for ln in env0 if ln.startswith("- **R-") or ln.startswith("- **NFR-")}
    for n in (120, 121, 122, 123, 125, 126, 127):
        key = env[n - 1].split("**")[1].split(" ")[0]
        rep(E, n, start_rows[key])
    rm(E, 155)
    return ops


def apply_scrub(work, ops):
    by_file = {}
    for op in ops:
        by_file.setdefault(op[0], []).append(op)
    for rel, file_ops in by_file.items():
        path = os.path.join(work, rel)
        lines = open(path, encoding="utf-8").read().split("\n")
        for f, n, expected, action, new in file_ops:
            if lines[n - 1] != expected:
                raise SystemExit(f"{f}:{n} is not the expected line")
        for f, n, expected, action, new in sorted(file_ops, key=lambda o: -o[1]):
            if action == "removed":
                del lines[n - 1]
            else:
                lines[n - 1] = new
        open(path, "w", encoding="utf-8").write("\n".join(lines))


def git_lines(rev, rel):
    out = subprocess.run(["git", "-C", SAVED_WORK, "show", f"{rev}:{rel}"], check=True, capture_output=True,
                         text=True).stdout
    return out.split("\n")


def export_head(dest):
    os.makedirs(dest)
    data = subprocess.run(["git", "-C", SAVED_WORK, "archive", "HEAD"], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(dest, filter="data")


FORBIDDEN = re.compile(r"browser-check|live-http-check|RUN_BROWSER_CHECK|ST-[12]\b")


def build_s1(texts, cand):
    s1 = os.path.join(ROOT, "s1")
    os.makedirs(s1)
    control, candidate = s1_packets(texts, cand)
    open(os.path.join(s1, "packet-control.txt"), "w", encoding="utf-8").write(control)
    open(os.path.join(s1, "packet-candidate.txt"), "w", encoding="utf-8").write(candidate)
    open(os.path.join(s1, "packet.diff"), "w", encoding="utf-8").write(
        unified(control, candidate, "packet-control.txt", "packet-candidate.txt"))

    # One scrubbed template, copied to each trial.
    template = os.path.join(HERE, "s1-work-template")
    if os.path.exists(template):
        raise SystemExit(f"{template} exists")
    export_head(template)
    for rel in ("scripts/browser-check.js", "scripts/live-http-check.js"):
        os.remove(os.path.join(template, rel))
    os.rmdir(os.path.join(template, "scripts"))
    docs = ["README.md", "docs/shiploop/architecture.md", "docs/shiploop/environment.md", "docs/shiploop/spec.md"]
    head_lines = {rel: open(os.path.join(template, rel), encoding="utf-8").read().split("\n") for rel in docs}
    start_lines = {rel: git_lines(STAGE_START, rel) for rel in docs}
    ops = scrub_ops(head_lines, start_lines)
    apply_scrub(template, ops)
    with open(os.path.join(s1, "scrub-removed.txt"), "w", encoding="utf-8") as fh:
        fh.write("# Scrub applied identically to all six S1 work/ copies (HEAD of the saved build, tracked files).\n"
                 "# Deleted files: scripts/browser-check.js, scripts/live-http-check.js (and the empty scripts/).\n"
                 "# One entry per line: file:HEAD-line-number<TAB>action<TAB>old text[<TAB>=> new text]\n"
                 f"# 'replaced' rows under ## Harnesses and suites get back their wording at {STAGE_START}"
                 " (the commit before the system-test-author stage).\n")
        for f, n, old, action, new in sorted(ops, key=lambda o: (o[0], o[1])):
            fh.write(f"{f}:{n}\t{action}\t{old}" + (f"\t=> {new}" if new is not None else "") + "\n")
    leftover = []
    for dirpath, _dirs, files in os.walk(template):
        for name in files:
            p = os.path.join(dirpath, name)
            for i, ln in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                if FORBIDDEN.search(ln):
                    leftover.append(f"{os.path.relpath(p, template)}:{i}")
    if leftover:
        raise SystemExit(f"scrub left mentions: {leftover}")

    run = [d for d in os.listdir(os.path.join(BUILD, ".shiploop-runs")) if d.startswith("work-")]
    if len(run) != 1:
        raise SystemExit(f"expected one run folder, found {run}")
    fields = os.path.join(BUILD, ".shiploop-runs", run[0], "run", "fields")
    handoff_files = sorted(f for f in os.listdir(fields)
                           if f.endswith(("-S1-criteria.md", "-S2-criteria.md", "-W1-test-cases.md")))
    if len(handoff_files) != 3:
        raise SystemExit(f"hand-off files: {handoff_files}")
    for f in handoff_files:
        for i, ln in enumerate(open(os.path.join(fields, f), encoding="utf-8"), 1):
            if FORBIDDEN.search(ln):
                raise SystemExit(f"hand-off {f}:{i} names a system script; scrub rule needed")

    prompt_head = (
        "You are the builder in a ShipLoop run, at the stage `system-test-author`. The earlier stages are done: the "
        "product in `./work` is built and its item tests pass with `node --test`. The system tests have not been "
        "written yet: writing them is this stage. ShipLoop's instructions for the stage are between the two rules "
        "below; do the stage.\n\n"
        "In this replay there are no KNOWLEDGE/ or RUN/ folders: the knowledge files are in `work/docs/shiploop/` "
        "(spec.md, architecture.md, environment.md) and the earlier results are in `./handoff/`; where the "
        "instructions tell you to record something in a KNOWLEDGE file, edit the file under `work/docs/shiploop/`. "
        "Commit nothing.\n\n"
        "When you are done, write the stage result as one JSON object to `./result.json` with every field the "
        "instructions name for this stage (at least `summary`, `system_commands`, `assumptions`, `evidence_refs`). "
        "Each `system_commands` row needs a `command` that runs from inside `work/`.\n\n"
        "Rules of this machine: never listen on port 3000 (another job holds it): start the server with the PORT "
        "environment variable set to a free port you pick; install or download nothing; a browser is at "
        "`/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` (start it headless with its own temporary "
        "profile folder and a free debugging port); stop every process you start, by its pid, before you finish; "
        "work only inside this trial folder.\n\n"
    )
    arms = assign_arms()
    for t, arm in arms.items():
        tdir = os.path.join(s1, t)
        os.makedirs(os.path.join(tdir, "handoff"))
        shutil.copytree(template, os.path.join(tdir, "work"))
        for f in handoff_files:
            shutil.copy2(os.path.join(fields, f), os.path.join(tdir, "handoff", f))
        packet = control if arm == "control" else candidate
        with open(os.path.join(tdir, "PROMPT.md"), "w", encoding="utf-8") as fh:
            fh.write(prompt_head + RULE + "\n" + packet.rstrip("\n") + "\n" + RULE + "\n")
        w = os.path.join(tdir, "work")
        subprocess.run(["git", "-C", w, "init", "-q"], check=True)
        top = subprocess.run(["git", "-C", w, "rev-parse", "--show-toplevel"], check=True, capture_output=True,
                             text=True).stdout.strip()
        if os.path.realpath(top) != os.path.realpath(w):
            raise SystemExit(f"git toplevel {top} is not {w}")
        subprocess.run(["git", "-C", w, "add", "--", "."], check=True)
        subprocess.run(["git", "-C", w, "-c", "user.email=sidetest@example.invalid", "-c", "user.name=side test",
                        "commit", "-q", "-m", "seed"], check=True)
    json.dump({"arms": arms, "note": "S1 system-test-author replay; never point a trial at this file"},
              open(os.path.join(s1, "arms.json"), "w"), indent=2)
    return arms


# ---------------------------------------------------------------- S2


def build_s2(texts, cand, request):
    s2 = os.path.join(ROOT, "s2")
    os.makedirs(s2)
    spec = texts["spec_duty"]
    start = spec.index("6. Assess non-functional requirements")
    end = spec.index("7. State and data assessment")
    control = spec[start:end]
    if texts["spec"][texts["spec"].index("6. Assess non-functional"):texts["spec"].index("7. State and data assessment")] != control:
        raise SystemExit("spec duty 6 differs between DUTIES and duty()")
    old = "observable criteria: a consistent visual system"
    candidate = once(control, old,
                     "observable criteria, each its own acceptance line naming what a check reads from the rendered "
                     "interface and the value that passes (reading the source confirms none): a consistent visual system")
    if norm(candidate) != norm(control).replace(norm(cand["E1_old"]), norm(cand["E1_new"]), 1) \
            or norm(control).count(norm(cand["E1_old"])) != 1:
        raise SystemExit("S2 candidate duty does not equal control + E1 word for word")
    open(os.path.join(s2, "duty-control.txt"), "w", encoding="utf-8").write(control)
    open(os.path.join(s2, "duty-candidate.txt"), "w", encoding="utf-8").write(candidate)
    open(os.path.join(s2, "duty.diff"), "w", encoding="utf-8").write(
        unified(control, candidate, "duty-control.txt", "duty-candidate.txt"))
    head = (
        f"You are the builder in a ShipLoop run, at the stage `spec`. The request is: {request}\n\n"
        "Do only the one duty of the stage quoted between the rules below. Where it names the UI visual-direction "
        "guide read `./guide-ui.md`; where it names the Requirements definition guide read "
        "`./guide-requirements.md`. Write the result, the `## Non-functional requirements` section of the spec, to "
        "`./spec-nfr.md`. Write nothing else and work only inside this folder.\n\n"
    )
    arms = assign_arms()
    for t, arm in arms.items():
        tdir = os.path.join(s2, t)
        os.makedirs(tdir)
        shutil.copy2(GUIDE_UI, os.path.join(tdir, "guide-ui.md"))
        shutil.copy2(GUIDE_REQ, os.path.join(tdir, "guide-requirements.md"))
        duty = control if arm == "control" else candidate
        with open(os.path.join(tdir, "PROMPT.md"), "w", encoding="utf-8") as fh:
            fh.write(head + RULE + "\n" + duty.rstrip("\n") + "\n" + RULE + "\n")
    json.dump({"arms": arms, "note": "S2 spec duty 6; never point a trial at this file"},
              open(os.path.join(s2, "arms.json"), "w"), indent=2)
    return arms


# ---------------------------------------------------------------- S3


def build_s3(texts, cand, request):
    s3 = os.path.join(ROOT, "s3")
    os.makedirs(s3)
    control = texts["plan_ui"]
    old = ("for the authorized art direction,\n     task hierarchy, design system, tokens, components and theme;")
    new = ("for the authorized art direction as values a fresh implementer can reproduce and a check can read from "
           "the rendered interface (every size of the type scale, the spacing scale, the palette tokens of both themes, "
           "the shape scale, the focal element of the primary activity, the one characteristic detail, each transition "
           "and its duration),\n     with the task hierarchy, design system, components and theme;")
    candidate = once(control, old, new)
    if norm(candidate) != norm(control).replace(norm(cand["E5_old"]), norm(cand["E5_new"]), 1) \
            or norm(control).count(norm(cand["E5_old"])) != 1:
        raise SystemExit("S3 candidate plan text does not equal control + E5 word for word")
    open(os.path.join(s3, "plan-control.txt"), "w", encoding="utf-8").write(control)
    open(os.path.join(s3, "plan-candidate.txt"), "w", encoding="utf-8").write(candidate)
    open(os.path.join(s3, "plan.diff"), "w", encoding="utf-8").write(
        unified(control, candidate, "plan-control.txt", "plan-candidate.txt"))
    head = (
        f"You are the builder in a ShipLoop run. The request is: {request}\n\n"
        "This replay covers two things only.\n\n"
        "(1) Planning the interface: do the part of the step-plan stage quoted between the rules below; where it "
        "names the UI visual-direction guide read `./guide-ui.md`, and where it names the plan record guide read "
        "`./guide-plan-record.md`. Write the decision record it asks for to `./architecture.md`.\n\n"
        "(2) Then build the page alone: write `./page/index.html`, one self-contained file (HTML, CSS and JavaScript, "
        "no network, no external font or script) that is the page `GET /` would serve, implementing what you "
        "recorded. The server is not part of this replay: inside the page's script put a small stand-in for "
        "`GET /api/new` and `POST /api/fire` (a fleet placed in the script) so the game is playable when the file is "
        "opened from disk.\n\n"
        "Install or download nothing, start no server, and work only inside this folder.\n\n"
    )
    arms = assign_arms()
    for t, arm in arms.items():
        tdir = os.path.join(s3, t)
        os.makedirs(tdir)
        shutil.copy2(GUIDE_UI, os.path.join(tdir, "guide-ui.md"))
        shutil.copy2(GUIDE_PLAN_RECORD, os.path.join(tdir, "guide-plan-record.md"))
        text = control if arm == "control" else candidate
        with open(os.path.join(tdir, "PROMPT.md"), "w", encoding="utf-8") as fh:
            fh.write(head + RULE + "\n" + text.rstrip("\n") + "\n" + RULE + "\n")
    json.dump({"arms": arms, "note": "S3 step-plan UI record + page; never point a trial at this file"},
              open(os.path.join(s3, "arms.json"), "w"), indent=2)
    return arms


def main():
    for d in ("s1", "s2", "s3"):
        if os.path.exists(os.path.join(ROOT, d)):
            raise SystemExit(f"{d}/ exists; fixtures are built once")
    texts = load_texts()
    cand = read_candidate()
    request = battleship_request()
    print("plan constant is in:", texts["plan_ui_stages"])
    a1 = build_s1(texts, cand)
    a2 = build_s2(texts, cand, request)
    a3 = build_s3(texts, cand, request)
    print(json.dumps({"s1": a1, "s2": a2, "s3": a3}))


if __name__ == "__main__":
    main()
