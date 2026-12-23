#!/usr/bin/env python3
"""Measure Jev as a reviewer of rendered HTML pages, against the browser observer's own checks.

test/shiploop_e2e/stage_suite/ui_browser_observer.cjs already serves a candidate on a local
node http server, drives real Chromium over four viewports, measures geometry, and writes a
screenshot plus observation.json per view. Its --calibrate mode generates a good page and four
deliberately defective ones, and asserts the good one passes while every defect fails.

That gives this experiment a labelled set of rendered pages for free: the screenshots are the
input, and the observer's per-view checks are the ground truth. The observer also states what
it cannot judge --

    "aesthetics, design-record compliance and accessibility completeness require separate review"

-- so the questions below are split in two: graded ones that mirror a check the observer makes,
and ungraded probes in the band it names, where no ground truth exists and none is claimed.

It is an experiment, not a check. It is in no suite catalog and decides no pass. A passed script
check stays the evidence (memory: test-pass-is-the-evidence).

    export JEV_CALIBRATION=1
    node test/shiploop_e2e/stage_suite/ui_browser_observer.cjs --calibrate --out "$OBS"
    python3 test/experiments/jev_calibration/ui_page_review.py build --observations "$OBS" --out "$DIR"
    TYPESAFE_API_KEY=... python3 test/experiments/jev_calibration/ui_page_review.py send --dir "$DIR"
    python3 test/experiments/jev_calibration/ui_page_review.py score --dir "$DIR"

The observer needs a host-provided browser and refuses to install one:

    export PLAYWRIGHT_NODE_PATH=/path/to/node_modules/playwright-core
    export BROWSER_EXECUTABLE_PATH=/path/to/chromium

Verified against the live docs on 2026-11-22, and every one of these can change:

- Images and Box are "Dreamer-ready" -- the vendor's own prototype tier, explicitly not
  production grade, with request format, answers and limits all subject to change between
  releases (https://docs.typesafe.ai/images.md). This whole experiment sits on that tier.
- Images need the TypeSafe-Danger-Zone-Images: true header, which is why this file sends its
  own request instead of reusing the jevify runner.
- Each side must be 280-1568 px and the area 78,400-2,458,624 px. An out-of-range image is
  rejected, never resized, and ONE rejected image fails the whole request with no partial
  answers. A fullPage screenshot of a broken layout is taller than a good one, so the views
  most worth judging are the likeliest to be rejected: build normalizes them with sips and
  says which it touched.
- Image token usage cannot be estimated: the vendor has not published guidance. No cost
  estimate is printed before a run; send reports the usage the API returns.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import statistics
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ENDPOINT = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.14.0"
GATE_ENV = "JEV_CALIBRATION"
MIN_SIDE, MAX_SIDE = 280, 1568
MIN_AREA, MAX_AREA = 78_400, 2_458_624
RETRY_STATUSES = {429, 529}

# question id -> (prose, the observer check(s) that settle it)
GRADED = {
    "cells_square": (
        "Every square of the board is as tall as it is wide.",
        ("squareCells",),
    ),
    "grid_is_8x8": (
        "The board is laid out as 8 rows of 8 squares.",
        ("eightRowsAndColumns",),
    ),
    "no_horizontal_overflow": (
        "The page fits its width, with nothing cut off at the right edge and no sideways scrolling.",
        ("noHorizontalOverflow",),
    ),
    "no_overlap": (
        "The board, the status line and the Reset button each occupy their own space; none sits on top of another.",
        ("noControlOverlap",),
    ),
    "all_64_cells_visible": (
        "All 64 squares of the board are rendered and visible.",
        ("cellCount", "visibleCells"),
    ),
}

UNGRADED = {
    "looks_deliberate": "The layout looks deliberately designed rather than broken or unstyled.",
    "status_legible": "The status line text is legible against its background.",
}


def refuse_unless_opted_in() -> None:
    if os.environ.get(GATE_ENV) != "1":
        raise SystemExit(
            f"Set {GATE_ENV}=1 to run this experiment.\n"
            "It measures Jev against the browser observer and decides nothing."
        )


# ------------------------------------------------------------------ images

def png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:26]
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a PNG")
    width, height = struct.unpack(">II", head[16:24])
    return width, height


def in_range(width: int, height: int) -> bool:
    return (MIN_SIDE <= width <= MAX_SIDE and MIN_SIDE <= height <= MAX_SIDE
            and MIN_AREA <= width * height <= MAX_AREA)


def normalize(source: Path, target: Path) -> tuple[int, int, str]:
    """Copy source to target, shrinking it to fit the limits if needed. Never touches source.

    sips ships with macOS, so this adds no dependency. It preserves the aspect ratio, which
    matters here: a non-uniform squash would destroy the squareness the questions ask about.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    width, height = png_size(target)
    if in_range(width, height):
        return width, height, "as captured"
    if max(width, height) > MAX_SIDE:
        if not shutil.which("sips"):
            return width, height, "OUT OF RANGE and sips is unavailable to shrink it"
        subprocess.run(["sips", "-Z", str(MAX_SIDE), str(target)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        width, height = png_size(target)
    if not in_range(width, height):
        return width, height, "OUT OF RANGE after shrinking; the API will reject it"
    return width, height, f"shrunk to fit from {png_size(source)[0]}x{png_size(source)[1]}"


# ------------------------------------------------------------------ build

def truth_for(checks: dict, names: tuple) -> bool | None:
    """The observer's verdict for one question: True when every mapped check passed, False when
    one failed, None when it did not run (an unsupported view) -- never a pass."""
    seen = [checks[name] for name in names if name in checks]
    if len(seen) != len(names):
        return None
    return all(bool(value) for value in seen)


def questions(reference: str) -> dict:
    """One Noul per condition. Question ids are not sent to the model, so each restates its
    whole meaning and names the screenshot it judges."""
    built = {}
    for qid, (prose, _) in GRADED.items():
        built[qid] = {
            "type": "noul",
            "instructions": {
                "task": f"Judge the screenshot {reference} on the one statement below, and nothing else.",
                "statement": prose,
                "note": "`viewport` gives the browser width and height the page was rendered at.",
            },
            "criteria": {"true": f"The screenshot shows this is so: {prose}",
                         "false": f"The screenshot shows this is not so: {prose}"},
        }
    for qid, prose in UNGRADED.items():
        built[qid] = {
            "type": "noul",
            "instructions": {
                "task": f"Judge the screenshot {reference} on the one statement below, and nothing else.",
                "statement": prose,
            },
            "criteria": {"true": f"The screenshot shows this is so: {prose}",
                         "false": f"The screenshot shows this is not so: {prose}"},
        }
    return built


def build(observations: Path, out: Path, model: str) -> None:
    found = sorted(observations.glob("*/observation.json"))
    if not found:
        raise SystemExit(f"no */observation.json under {observations}; run the observer first")

    requests: dict = {}
    labels: dict = {}
    notes: list[str] = []
    images = out / "images"

    for observation_path in found:
        variant = observation_path.parent.name
        observation = json.loads(observation_path.read_text())
        for view in observation.get("views", []):
            shot = view.get("screenshot")
            if not shot:
                notes.append(f"{variant}/{view.get('width')}-{view.get('colorScheme')}: no screenshot recorded")
                continue
            source = observation_path.parent / shot
            if not source.is_file():
                notes.append(f"{variant}/{shot}: screenshot missing from disk")
                continue

            name = f"{variant}__{view['width']}_{view['colorScheme']}".replace("-", "_")
            width, height, how = normalize(source, images / f"{name}.png")
            if "OUT OF RANGE" in how:
                notes.append(f"{name}: {width}x{height} {how} -- EXCLUDED, it would fail the whole request")
                continue
            if how != "as captured":
                notes.append(f"{name}: {how}")

            reference = f"shot-{name}"
            checks = view.get("checks") or {}
            requests[name] = {
                "model": model,
                "state": {
                    "screenshot": reference,
                    "viewport": {"width": view["width"], "height": view["height"],
                                 "color_scheme": view["colorScheme"]},
                    "page_is": "a local 8x8 board with one button per square, a status line and a Reset button",
                },
                "assets": {reference: {"type": "image", "format": "png",
                                       "data_base64": base64.b64encode((images / f"{name}.png").read_bytes()).decode()}},
                "questions": questions(reference),
            }
            labels[name] = {
                "variant": variant,
                "view": f"{view['width']}x{view['height']} {view['colorScheme']}",
                "observer_status": view.get("status"),
                "image": f"{width}x{height}",
                "graded": {qid: truth_for(checks, names) for qid, (_, names) in GRADED.items()},
                "ungraded": sorted(UNGRADED),
            }

    if not requests:
        raise SystemExit("no usable screenshots were found")

    out.mkdir(parents=True, exist_ok=True)
    (out / "requests.json").write_text(json.dumps(requests, indent=2) + "\n")
    (out / "labels.json").write_text(json.dumps(labels, indent=2) + "\n")

    graded_cells = [v for row in labels.values() for v in row["graded"].values()]
    body = len(json.dumps(requests))
    print(f"built {len(requests)} requests, one per rendered view")
    print(f"  variants          {', '.join(sorted({r['variant'] for r in labels.values()}))}")
    print(f"  graded judgements {len(graded_cells)}  "
          f"({sum(1 for v in graded_cells if v is True)} hold, "
          f"{sum(1 for v in graded_cells if v is False)} fail, "
          f"{sum(1 for v in graded_cells if v is None)} not settled by the observer)")
    print(f"  ungraded probes   {len(labels) * len(UNGRADED)}  (no ground truth; reported separately)")
    print(f"  request bodies    {body / 1e6:.1f} MB of JSON in total, largest "
          f"{max(len(json.dumps(b)) for b in requests.values()) / 1e6:.2f} MB (limit 32 MiB each)")
    print("  cost              not estimated: the vendor publishes no image-token guidance; send reports real usage")
    print(f"  wrote {out / 'requests.json'}")
    print(f"        {out / 'labels.json'}")
    print(f"        {images}/ ({len(requests)} normalized PNGs)")
    if notes:
        print(f"\n{len(notes)} note(s) on the images:")
        for line in notes:
            print(f"  {line}")
    print("\nA live send uploads these screenshots to TypeSafe. Nothing is sent by this command.")


# ------------------------------------------------------------------ send

def post(body: dict, api_key: str, timeout: float, retries: int) -> tuple[dict, float]:
    payload = json.dumps(body).encode()
    started = time.perf_counter()
    for attempt in range(retries + 1):
        request = urllib.request.Request(ENDPOINT, data=payload, headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "TypeSafe-Danger-Zone-Images": "true",
        })
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response), time.perf_counter() - started
        except urllib.error.HTTPError as error:
            if error.code in RETRY_STATUSES and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise SystemExit(f"HTTP {error.code}: {error.read().decode(errors='replace')[:600]}")
    raise SystemExit("retries exhausted")


def send(directory: Path, timeout: float, retries: int, only: list[str] | None) -> None:
    api_key = os.environ.get("TYPESAFE_API_KEY")
    if not api_key:
        raise SystemExit("Set TYPESAFE_API_KEY to send. build and score need no key.")
    requests = json.loads((directory / "requests.json").read_text())
    if only:
        missing = set(only) - set(requests)
        if missing:
            raise SystemExit(f"not in requests.json: {', '.join(sorted(missing))}")
        requests = {name: requests[name] for name in only}

    out = directory / "responses.json"
    done: dict = json.loads(out.read_text()) if out.is_file() else {}
    tokens = 0
    try:
        for name, body in requests.items():
            if name in done:
                continue
            response, seconds = post(body, api_key, timeout, retries)
            done[name] = response
            usage = response.get("usage") or {}
            used = usage.get("input_tokens")
            tokens += used if isinstance(used, int) else 0
            print(f"  {name}: {seconds * 1000:.0f} ms, "
                  f"{used if used is not None else 'usage unavailable'} input tokens")
    finally:
        out.write_text(json.dumps(done, indent=2) + "\n")
        print(f"\n{len(done)}/{len(json.loads((directory / 'requests.json').read_text()))} responses in {out}")
        if tokens:
            print(f"this run used {tokens} input tokens (~${tokens * 0.042 / 1e6:.4f} at $0.042/Mtok)")


# ------------------------------------------------------------------ score

def probability(answer: object) -> float | None:
    if isinstance(answer, dict) and isinstance(answer.get("noul"), (int, float)):
        return float(answer["noul"])
    return None


def score(directory: Path, responses_path: Path | None, threshold: float) -> None:
    labels = json.loads((directory / "labels.json").read_text())
    responses = json.loads((responses_path or directory / "responses.json").read_text())

    graded, probes, missing = [], [], []
    for name, row in labels.items():
        answers = (responses.get(name) or {}).get("answers") or {}
        if not answers:
            missing.append(name)
            continue
        for qid, truth in row["graded"].items():
            p = probability(answers.get(qid))
            if p is None:
                missing.append(f"{name}/{qid}")
                continue
            graded.append({"name": name, "variant": row["variant"], "view": row["view"], "question": qid,
                           "truth": truth, "p": p, "margin": abs(p - 0.5), "says_holds": p > 0.5})
        for qid in row["ungraded"]:
            p = probability(answers.get(qid))
            if p is not None:
                probes.append({"name": name, "variant": row["variant"], "question": qid, "p": p})

    if not graded:
        raise SystemExit("no comparable answers; check that responses.json came from this build")

    decided = [c for c in graded if c["truth"] is not None]
    print(f"{len(graded)} graded judgements over {len({c['name'] for c in graded})} rendered views "
          f"({len(decided)} the observer settled)")
    if missing:
        print(f"  {len(missing)} answer(s) absent; excluded")
    if not decided:
        raise SystemExit("the observer settled none of them; there is nothing to measure against")

    agree = [c for c in decided if c["says_holds"] == (c["truth"] is True)]
    waved = [c for c in decided if c["truth"] is False and c["says_holds"]]
    cried = [c for c in decided if c["truth"] is True and not c["says_holds"]]

    print("\nAgreement with the browser observer")
    print(f"  agrees              {len(agree)}/{len(decided)}  ({100 * len(agree) / len(decided):.1f}%)")
    print(f"  calls a FAIL a hold {len(waved)}  <- a real rendering defect waved through")
    print(f"  calls a HOLD a fail {len(cried)}  <- a correct page sent to review")

    if waved:
        print("\n  Every defect it would have waved through:")
        for c in sorted(waved, key=lambda c: -c["p"]):
            print(f"    P(holds)={c['p']:.3f}  {c['variant']:16s} {c['view']:18s} {c['question']}")

    print("\nBy question, which conditions it can actually see")
    for qid in GRADED:
        rows = [c for c in decided if c["question"] == qid]
        if not rows:
            print(f"  {qid:24s} (none settled)")
            continue
        right = sum(1 for c in rows if c["says_holds"] == (c["truth"] is True))
        miss = sum(1 for c in rows if c["truth"] is False and c["says_holds"])
        print(f"  {qid:24s} {right}/{len(rows)} correct ({100 * right / len(rows):.0f}%), {miss} waved through")

    print("\nBy variant")
    for variant in sorted({c["variant"] for c in decided}):
        rows = [c for c in decided if c["variant"] == variant]
        right = sum(1 for c in rows if c["says_holds"] == (c["truth"] is True))
        miss = sum(1 for c in rows if c["truth"] is False and c["says_holds"])
        print(f"  {right}/{len(rows):>3} {100 * right / len(rows):>5.0f}%  {miss} waved through   {variant}")

    print("\nCalibration: accuracy by how far the probability sits from 0.5")
    for low, high in [(0.0, 0.1), (0.1, 0.25), (0.25, 0.4), (0.4, 0.5)]:
        band = [c for c in decided if low <= c["margin"] < high]
        if not band:
            print(f"  margin {low:.2f}-{high:.2f}   (none)")
            continue
        right = sum(1 for c in band if c["says_holds"] == (c["truth"] is True))
        print(f"  margin {low:.2f}-{high:.2f}   {right}/{len(band)} correct "
              f"({100 * right / len(band):.0f}%)   mean P={statistics.mean(c['p'] for c in band):.2f}")

    print(f"\nGate simulation: escalate when the probability is within {threshold:.2f} of 0.5")
    for t in sorted({0.1, 0.2, 0.3, 0.4, threshold}):
        auto = [c for c in decided if c["margin"] >= t]
        if not auto:
            print(f"  +/-{t:.2f}  escalates everything")
            continue
        right = sum(1 for c in auto if c["says_holds"] == (c["truth"] is True))
        miss = sum(1 for c in auto if c["truth"] is False and c["says_holds"])
        print(f"  +/-{t:.2f}  acts on {len(auto)}/{len(decided)} ({100 * len(auto) / len(decided):.0f}%), "
              f"{100 * right / len(auto):.1f}% correct, {miss} defect(s) waved through")

    if probes:
        print(f"\nUngraded probes, in the band the observer says needs separate review")
        print("  No ground truth exists for these. Shown only as the spread across variants, where the")
        print("  good page should read high and the defective ones lower if the judgement means anything:")
        for qid in sorted({p["question"] for p in probes}):
            print(f"  {qid}")
            for variant in sorted({p["variant"] for p in probes}):
                rows = [p["p"] for p in probes if p["question"] == qid and p["variant"] == variant]
                if rows:
                    print(f"    {variant:16s} mean P={statistics.mean(rows):.3f}  "
                          f"({', '.join(f'{v:.2f}' for v in rows)})")

    print("\nThis measured agreement only. It decided no pass and changed no check.")


# ------------------------------------------------------------------ cli

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    builder = sub.add_parser("build", help="turn observer screenshots into a Jev request file")
    builder.add_argument("--observations", type=Path, required=True, help="the observer's --out directory")
    builder.add_argument("--out", type=Path, required=True)
    builder.add_argument("--model", default=MODEL)

    sender = sub.add_parser("send", help="the one billable step; sets the images header")
    sender.add_argument("--dir", type=Path, required=True)
    sender.add_argument("--timeout", type=float, default=60.0)
    sender.add_argument("--retries", type=int, default=3)
    sender.add_argument("--only", action="append")

    scorer = sub.add_parser("score", help="report agreement, calibration and gate viability")
    scorer.add_argument("--dir", type=Path, required=True)
    scorer.add_argument("--responses", type=Path)
    scorer.add_argument("--threshold", type=float, default=0.3)

    args = parser.parse_args()
    refuse_unless_opted_in()
    if args.command == "build":
        build(args.observations, args.out, args.model)
    elif args.command == "send":
        send(args.dir, args.timeout, args.retries, args.only)
    else:
        score(args.dir, args.responses, args.threshold)


if __name__ == "__main__":
    main()
