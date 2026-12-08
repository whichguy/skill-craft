"""Scorer for side test S3 (the step-plan UI record and the page built from it).

Usage (python3 -B -I score_s3.py ...):
  score [<trial dir> ...]     default: ROOT/s3/t1..t6. For each: shoot_s3.js on <dir>/page/index.html (headless
                              Chrome, file:// URL, own profile, debugging port 0, stopped by pid), writes
                              <dir>/measures.json and <dir>/../shots/<name>-{wide-light,wide-dark,narrow-light,
                              wide-light-played}.png; counts concrete values in <dir>/architecture.md.
  score-tsv <trial-paths.tsv> the `s3` rows of the coordinator's table (test, trial, path): each trial is scored
                              under its trial name; measures.json goes to scoring/s3/<trial>/, shots to ROOT/s3/shots/.
  table                       ROOT/s3/scores.md (no arm column) and ROOT/s3/scores-unblinded.md (with it).

The driver runs under the S1 scorer's sandbox (bind and connect on port 3000 refused) with the Chrome --no-sandbox
guard, so a page that calls localhost:3000 cannot reach whatever holds that port.
"""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
S3 = os.path.join(ROOT, "s3")
SHOOT = os.path.join(ROOT, "shoot_s3.js")
TMP = os.path.join(ROOT, "scoring", "s3")
NODE = shutil.which("node") or "node"
GUARD = os.path.join(ROOT, "sidetest_guard.js")
SANDBOX = ["/usr/bin/sandbox-exec", "-p", '(version 1)(allow default)(deny network-bind (local ip "*:3000"))'
                                         '(deny network-outbound (remote ip "*:3000"))']

SIZE_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?:px|rem)\b")
COLOUR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\(")
DURATION_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?:ms|s)\b|(?<![\w.])\d+(?:\.\d+)?\s(?:ms|milliseconds?|seconds?)\b")


def count_values(path):
    if not os.path.exists(path):
        return None
    text = open(path, encoding="utf-8", errors="replace").read()
    return {"sizes_px_rem": len(SIZE_RE.findall(text)), "colours": len(COLOUR_RE.findall(text)),
            "durations": len(DURATION_RE.findall(text)), "chars": len(text)}


def leftovers(pgid, paths):
    found = {}
    for line in subprocess.run(["ps", "-axo", "pid=,pgid=,command="], check=False, capture_output=True,
                               text=True).stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        pid, pg, cmd = int(parts[0]), int(parts[1]), parts[2]
        if (pgid and pg == pgid) or any(p in cmd for p in paths):
            found[pid] = cmd[:160]
    found.pop(os.getpid(), None)
    return found


def stop(found):
    for pid in found:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    return {str(k): v for k, v in found.items()}


def score_one(tdir, name=None, out_dir=None):
    tdir = os.path.abspath(tdir)
    name = name or os.path.basename(tdir)
    page = os.path.join(tdir, "page", "index.html")
    out = {"trial": name, "page": page, "architecture_values": count_values(os.path.join(tdir, "architecture.md"))}
    if not os.path.exists(page):
        out["error"] = "no page/index.html"
    else:
        shots = os.path.join(S3, "shots") if out_dir else os.path.join(os.path.dirname(tdir), "shots")
        os.makedirs(shots, exist_ok=True)
        tmpdir = os.path.join(TMP, f"{name}-{time.strftime('%H%M%S')}")
        os.makedirs(tmpdir)
        env = {k: v for k, v in os.environ.items() if k not in ("NODE_OPTIONS", "PORT", "NODE_TEST_CONTEXT")}
        env["TMPDIR"] = tmpdir + "/"
        env["NODE_OPTIONS"] = f"--require {GUARD}"
        env["SIDETEST_GUARD_LOG"] = os.path.join(tmpdir, "guard.log")
        proc = subprocess.Popen(SANDBOX + [NODE, SHOOT, page, tmpdir, os.path.join(shots, name)], cwd=tmpdir, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            so, se = proc.communicate(timeout=180)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            so, se = proc.communicate()
        out["stopped_leftovers"] = stop(leftovers(proc.pid, [tmpdir]))
        line = so.strip().splitlines()[-1] if so.strip() else ""
        try:
            out.update(json.loads(line))
        except ValueError:
            out["error"] = f"driver printed no JSON: {se[-400:]}"
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir or tdir, "measures.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print(f"{name}: {'error: ' + out['error'] if out.get('error') else 'measured'}", flush=True)
    return out


HEAD = ["trial", "font sizes (n)", "largest / body text size", "border radii (n)", "largest radius px",
        "gradient elements", "moving elements (visible)", "@keyframes", "sideways overflow at 375 px",
        "lowest text contrast light", "lowest text contrast dark", "AA text failures light/dark",
        "smallest button at 375 (w x h)", "console errors load/clicks", "squares found / clicked / page changed",
        "architecture.md values: sizes / colours / durations"]


def fmt_row(name, m):
    av = m.get("architecture_values")
    avs = f"{av['sizes_px_rem']} / {av['colours']} / {av['durations']}" if av else "no architecture.md"
    if m.get("error"):
        return [name, f"error: {m['error']}"] + [""] * (len(HEAD) - 3) + [avs]
    wl, wd, nl, b = m["wideLight"], m["wideDark"], m["narrowLight"], m.get("board", {})
    mc = lambda x: f"{x['minContrast']['contrast']} ({x['minContrast']['desc'][:28]})" if x.get("minContrast") else "-"
    return [name, str(wl["distinctFontSizes"]), f"{wl['largestToBody']} ({wl['bodyTextFontSize']})",
            str(wl["distinctRadii"]), str(wl["largestRadiusPx"]), str(wl["gradientElements"]),
            f"{wl['movingElements']} ({wl['movingVisibleElements']})", str(wl["keyframesRules"]),
            str(nl["overflow"]), mc(wl), mc(wd), f"{wl['aaFailures']}/{wd['aaFailures']}",
            f"{nl['smallestButtonWidth']} x {nl['smallestButtonHeight']}",
            f"{m['consoleErrors']['load']}/{m['consoleErrors']['clicks']}",
            f"{b.get('found')} / {b.get('clicked')} / {b.get('changed')}", avs]


def write_table(path, rows, with_arm, arms, title):
    head = HEAD[:1] + (["arm"] if with_arm else []) + HEAD[1:]
    lines = [f"# {title}", "",
             "Measured from computed style in headless Chrome (file:// URL). Light and dark = prefers-color-scheme "
             "emulated at 1280x800; 375 = a plain 375x812 viewport (no mobile emulation). Contrast = WCAG 2 ratio of "
             "each visible text element's colour against the nearest opaque background behind it. Console errors: on "
             "a fresh light load, then during about ten clicks on squares. Architecture values: plain regex counts of "
             "px/rem sizes, colour values and durations in architecture.md. Screenshots: s3/shots/<trial>-*.png.", "",
             "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for name, m in rows:
        r = fmt_row(name, m)
        if with_arm:
            r = r[:1] + [arms.get(name, "?")] + r[1:]
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in r) + " |")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return lines


def table():
    arms = json.load(open(os.path.join(S3, "arms.json"), encoding="utf-8"))["arms"]
    rows = []
    for t in sorted(arms):
        p = os.path.join(TMP, t, "measures.json")
        if not os.path.exists(p):
            p = os.path.join(S3, t, "measures.json")
        rows.append((t, json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"error": "not scored"}))
    blind = write_table(os.path.join(S3, "scores.md"), rows, False, arms, "S3 page measures (blind)")
    write_table(os.path.join(S3, "scores-unblinded.md"), rows, True, arms, "S3 page measures (with arms)")
    print("\n".join(blind))


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "score":
        dirs = sys.argv[2:] or [os.path.join(S3, f"t{n}") for n in range(1, 7)]
        for d in dirs:
            score_one(d)
    elif len(sys.argv) == 3 and sys.argv[1] == "score-tsv":
        for line in open(sys.argv[2], encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 3 and parts[0] == "s3":
                score_one(parts[2], name=parts[1], out_dir=os.path.join(TMP, parts[1]))
    elif len(sys.argv) == 2 and sys.argv[1] == "table":
        table()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
