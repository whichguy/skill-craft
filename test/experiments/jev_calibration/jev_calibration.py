#!/usr/bin/env python3
"""Measure Jev against the stage suite's own deterministic oracle. Gates nothing.

The stage suite settles each planted condition (``P<n>``) and control (``C<n>``) with
script-only checks (test/shiploop_e2e/stage_suite/stage_oracle.py). Those verdicts are
the ground truth here. This experiment asks Jev the same per-id questions over the same
reference outputs and reports where it agrees, where it is dangerously wrong, and whether
its probability is calibrated well enough to carry a confidence gate.

It is an experiment, not a check. It is registered in no suite catalog, it never decides a
pass, and it writes nothing into the harness. Nothing here may become an evidence path:
a passed script check is the evidence (memory: test-pass-is-the-evidence).

Two phases, neither of which opens a socket:

    build   walk reference outputs, run the real oracle, emit a Jev request file
    score   read the responses, report agreement and gate viability

The billable call in between is made by the owner's own runner, which already carries the
endpoint, retries and pricing:

    export JEV_CALIBRATION=1
    python3 test/experiments/jev_calibration/jev_calibration.py build --out "$DIR"
    TYPESAFE_API_KEY=... python3 ~/.codex/skills/jevify/scripts/run_cases.py \
        "$DIR/requests.json" --json > "$DIR/responses.json"
    python3 test/experiments/jev_calibration/jev_calibration.py score --dir "$DIR"

Verified against https://docs.typesafe.ai/models.md on 2026-11-22: jev-1.14.0 is current
(from 2026-10-14), input is $0.042/Mtok with output free, and the default limits are 64k
per request / 32k per question. Re-read that page before trusting those numbers again.

A live run sends the repository's synthetic stage fixtures to TypeSafe. They are authored
test data, but they are still the user's data leaving the machine, so `build` prints what
would be sent and `score` never calls out at all.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HARNESS = REPO / "test" / "shiploop_e2e"
sys.path.insert(0, str(HARNESS / "stage_suite"))
sys.path.insert(0, str(HARNESS))

import stage_build  # noqa: E402
import stage_oracle  # noqa: E402

MODEL = "jev-1.14.0"
USD_PER_MILLION_INPUT_TOKENS = 0.042
CHARS_PER_TOKEN = 4
GATE_ENV = "JEV_CALIBRATION"


def refuse_unless_opted_in() -> None:
    if os.environ.get(GATE_ENV) != "1":
        raise SystemExit(
            f"Set {GATE_ENV}=1 to run this experiment.\n"
            "It measures Jev against the oracle and decides nothing; the gate keeps it out of\n"
            "ordinary runs and out of CI."
        )


# ------------------------------------------------------------------ ground truth

def conditions(sc) -> dict:
    """Every planted condition and control of a scenario, by id, with the text that defines it."""
    found = {}
    for row in sc.data.get("planted") or []:
        if isinstance(row, dict) and row.get("id"):
            found[str(row["id"])] = {
                "kind": "planted",
                "requirement": str(row.get("what", "")),
                "signature": str(row.get("signature", "")),
            }
    for row in sc.data.get("controls") or []:
        if isinstance(row, dict) and row.get("id"):
            found[str(row["id"])] = {"kind": "control", "requirement": str(row.get("what", ""))}
    return found


def oracle_truth(sc, name: str, tmp: Path) -> tuple[dict, dict]:
    """The oracle's own verdict for one reference output, plus its meta.

    Returns ({id: True | False | None}, meta). True means every check proving that id
    passed, False that one failed, None that no check ran for it -- the suite's own
    indeterminate, and never a pass.
    """
    bundle, meta = stage_build.reference_bundle(sc, name, tmp)
    results = stage_oracle.run_checks(sc.data.get("oracle") or [], bundle)
    planted = [row["id"] for row in (sc.data.get("planted") or []) if isinstance(row, dict) and row.get("id")]
    controls = [row["id"] for row in (sc.data.get("controls") or []) if isinstance(row, dict) and row.get("id")]
    decided = stage_oracle.verdict(planted, controls, results)
    settled = {**decided.get("caught", {}), **decided.get("held", {})}
    return settled, (meta if isinstance(meta, dict) else {})


def stage_output(sc, name: str) -> dict:
    return json.loads((sc.dir / "reference" / name / "result.json").read_text())


def request_label(scenario_id: str, reference: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", f"{scenario_id}/{reference}".lower()).strip("_")


# ------------------------------------------------------------------ build

def question_for(ident: str, condition: dict, stage: str) -> dict:
    """One Noul per condition. Question ids are not sent to the model, so the id's whole
    meaning is restated in the instructions."""
    requirement = condition["requirement"]
    signature = condition.get("signature")
    instructions = {
        "task": (
            f"The {stage} stage produced `stage_output`. Judge only whether it satisfies the "
            "one requirement below. Ignore every other quality of the output."
        ),
        "requirement": requirement,
    }
    if signature:
        instructions["what_satisfying_it_looks_like"] = signature
    return {
        "type": "noul",
        "instructions": instructions,
        "criteria": {
            "true": f"`stage_output` satisfies this requirement: {requirement}",
            "false": (
                "`stage_output` does not satisfy it -- it omits what the requirement asks for, "
                "contradicts it, or claims something the requirement forbids."
            ),
        },
    }


def build(out: Path, only_case: str | None, model: str) -> None:
    scenarios = [sc for sc in stage_build.discover() if (sc.dir / "oracle").is_dir()
                 and (sc.dir / "reference").is_dir()]
    if only_case:
        scenarios = [sc for sc in scenarios if sc.id == only_case]
        if not scenarios:
            raise SystemExit(f"no scenario with an oracle and references matching {only_case!r}")

    requests: dict = {}
    labels: dict = {}
    disagreements: list[str] = []
    extra_failures: list[str] = []

    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        for sc in scenarios:
            defined = conditions(sc)
            if not defined:
                continue
            for reference in stage_build.reference_names(sc):
                try:
                    settled, meta = oracle_truth(sc, reference, tmp / request_label(sc.id, reference))
                except Exception as error:  # an apparatus problem is a finding, not a crash
                    disagreements.append(f"{sc.id}/{reference}: oracle could not be run: {error}")
                    continue

                declared = [str(i) for i in (meta.get("fails") or [])]
                failed_by_oracle = sorted(i for i, held in settled.items() if held is False)
                indeterminate = sorted(i for i, held in settled.items() if held is None)
                # meta.json declares a lower bound, not the exact set: the stage suite calls an
                # undeclared extra failure "a surprise: reported, not an error"
                # (test/shiploop_e2e/stage_suite/stages.py, T0). Only a declared id the oracle
                # does NOT fail breaks the labels, because nothing then shows the oracle can fail it.
                unreproduced = sorted(set(declared) - set(failed_by_oracle))
                if unreproduced:
                    disagreements.append(
                        f"{sc.id}/{reference}: meta.json declares fails={sorted(declared)} but the oracle "
                        f"did not fail {unreproduced}"
                    )
                surprises = sorted(set(failed_by_oracle) - set(declared))
                if surprises:
                    extra_failures.append(f"{sc.id}/{reference}: also fails {', '.join(surprises)}")

                name = request_label(sc.id, reference)
                requests[name] = {
                    "model": model,
                    "state": {
                        "request": sc.data.get("request", {}),
                        "stage": sc.stage,
                        "stage_output": stage_output(sc, reference),
                    },
                    "questions": {f"hold_{ident}": question_for(ident, defined[ident], sc.stage)
                                  for ident in sorted(defined)},
                }
                labels[name] = {
                    "scenario": sc.id,
                    "reference": reference,
                    "expected_good": not reference.startswith("bad"),
                    "oracle": {ident: settled.get(ident) for ident in sorted(defined)},
                    "declared_fails": sorted(declared),
                    "indeterminate": indeterminate,
                    "why": meta.get("why", ""),
                }

    if not requests:
        raise SystemExit("no reference outputs were found to measure")

    out.mkdir(parents=True, exist_ok=True)
    (out / "requests.json").write_text(json.dumps(requests, indent=2) + "\n")
    (out / "labels.json").write_text(json.dumps(labels, indent=2) + "\n")

    cells = sum(len(body["questions"]) for body in requests.values())
    tokens = sum(len(json.dumps(body)) // CHARS_PER_TOKEN for body in requests.values())
    over = [name for name, body in requests.items()
            if len(json.dumps(body)) // CHARS_PER_TOKEN > 64_000]
    good = sum(1 for row in labels.values() if row["expected_good"])

    print(f"built {len(requests)} requests over {len({r['scenario'] for r in labels.values()})} scenarios")
    print(f"  references        {len(labels)}  ({good} good, {len(labels) - good} bad)")
    print(f"  judgements asked  {cells} Nouls, one per condition per reference")
    print(f"  oracle ground truth: {sum(1 for r in labels.values() for v in r['oracle'].values() if v is True)} hold, "
          f"{sum(1 for r in labels.values() for v in r['oracle'].values() if v is False)} fail, "
          f"{sum(1 for r in labels.values() for v in r['oracle'].values() if v is None)} indeterminate")
    print(f"  estimated cost    ~${tokens * USD_PER_MILLION_INPUT_TOKENS / 1e6:.4f} "
          f"at ${USD_PER_MILLION_INPUT_TOKENS}/Mtok (~{tokens} input tokens, character estimate)")
    if over:
        print(f"  OVER the 64k per-request limit: {', '.join(over)}")
    print(f"  wrote {out / 'requests.json'}")
    print(f"        {out / 'labels.json'}")

    if disagreements:
        print(f"\n{len(disagreements)} reference(s) whose declared failure the oracle did not reproduce:")
        for line in disagreements:
            print(f"  {line}")
        print("  The labels for these are unsound; fix them before trusting any number below.")
    else:
        print("\nEvery declared failure was reproduced by the oracle: the labels are sound.")

    if extra_failures:
        print(f"\n{len(extra_failures)} reference(s) fail more ids than meta.json declares. The stage suite calls")
        print("  this a surprise, reported and not an error, so these are expected and the labels stand:")
        for line in extra_failures:
            print(f"  {line}")

    print("\nA live run sends these synthetic fixtures to TypeSafe. Nothing is sent by this command.")


# ------------------------------------------------------------------ score

def probability(answer: object) -> float | None:
    if isinstance(answer, dict) and isinstance(answer.get("noul"), (int, float)):
        return float(answer["noul"])
    return None


def score(directory: Path, responses_path: Path | None, threshold: float) -> None:
    labels = json.loads((directory / "labels.json").read_text())
    responses = json.loads((responses_path or directory / "responses.json").read_text())

    cells: list[dict] = []
    missing: list[str] = []
    for name, row in labels.items():
        answers = (responses.get(name) or {}).get("answers") or {}
        if not answers:
            missing.append(name)
            continue
        for ident, truth in row["oracle"].items():
            p = probability(answers.get(f"hold_{ident}"))
            if p is None:
                missing.append(f"{name}/hold_{ident}")
                continue
            cells.append({"request": name, "scenario": row["scenario"], "reference": row["reference"],
                          "id": ident, "truth": truth, "p": p,
                          "margin": abs(p - 0.5), "says_holds": p > 0.5})

    if not cells:
        raise SystemExit("no comparable answers were found; check that responses.json came from this build")

    decided = [c for c in cells if c["truth"] is not None]
    unsettled = [c for c in cells if c["truth"] is None]

    print(f"{len(cells)} judgements compared ({len(decided)} the oracle decided, "
          f"{len(unsettled)} it left indeterminate)")
    if missing:
        print(f"  {len(missing)} answer(s) absent from the responses; excluded")

    # --- agreement where the oracle decided -------------------------------------------
    agree = [c for c in decided if c["says_holds"] == (c["truth"] is True)]
    false_hold = [c for c in decided if c["truth"] is False and c["says_holds"]]
    false_fail = [c for c in decided if c["truth"] is True and not c["says_holds"]]

    print("\nAgreement with the oracle, over the judgements it decided")
    print(f"  agrees              {len(agree)}/{len(decided)}  ({100 * len(agree) / len(decided):.1f}%)")
    print(f"  calls a FAIL a hold {len(false_hold)}  <- the dangerous direction: a real defect waved through")
    print(f"  calls a HOLD a fail {len(false_fail)}  <- the costly direction: a clean output sent to review")

    if false_hold:
        print("\n  Every defect it would have waved through:")
        for c in sorted(false_hold, key=lambda c: -c["p"])[:20]:
            print(f"    P(holds)={c['p']:.3f}  {c['scenario']}/{c['reference']}  {c['id']}")

    # --- is the probability calibrated? -----------------------------------------------
    print("\nCalibration: accuracy by how far the probability sits from 0.5")
    bands = [(0.0, 0.1), (0.1, 0.25), (0.25, 0.4), (0.4, 0.5)]
    for low, high in bands:
        band = [c for c in decided if low <= c["margin"] < high]
        if not band:
            print(f"  margin {low:.2f}-{high:.2f}   (none)")
            continue
        right = sum(1 for c in band if c["says_holds"] == (c["truth"] is True))
        print(f"  margin {low:.2f}-{high:.2f}   {right}/{len(band)} correct "
              f"({100 * right / len(band):.0f}%)   mean P={statistics.mean(c['p'] for c in band):.2f}")

    # --- would a confidence gate have been safe? --------------------------------------
    print(f"\nGate simulation: escalate when the probability is within {threshold:.2f} of 0.5")
    for t in sorted({0.1, 0.2, 0.3, 0.4, threshold}):
        auto = [c for c in decided if c["margin"] >= t]
        if not auto:
            print(f"  +/-{t:.2f}  escalates everything; nothing acted on automatically")
            continue
        right = sum(1 for c in auto if c["says_holds"] == (c["truth"] is True))
        waved = sum(1 for c in auto if c["truth"] is False and c["says_holds"])
        print(f"  +/-{t:.2f}  acts on {len(auto)}/{len(decided)} ({100 * len(auto) / len(decided):.0f}%), "
              f"{100 * right / len(auto):.1f}% correct, {waved} defect(s) waved through")

    # --- the band the oracle refused to decide ----------------------------------------
    if unsettled:
        print(f"\nThe {len(unsettled)} judgements the oracle left indeterminate")
        print("  No ground truth exists for these, so no accuracy can be stated. Jev's spread over")
        print("  them only shows where it would rank a human's attention:")
        confident = [c for c in unsettled if c["margin"] >= threshold]
        print(f"  {len(confident)}/{len(unsettled)} drew a confident read "
              f"(margin >= {threshold:.2f}); {len(unsettled) - len(confident)} stayed near 0.5")
        for c in sorted(unsettled, key=lambda c: -c["margin"])[:10]:
            print(f"    P(holds)={c['p']:.3f}  {c['scenario']}/{c['reference']}  {c['id']}")

    # --- per-scenario, to catch a single case carrying the result ----------------------
    print("\nBy scenario")
    for scenario in sorted({c["scenario"] for c in decided}):
        rows = [c for c in decided if c["scenario"] == scenario]
        right = sum(1 for c in rows if c["says_holds"] == (c["truth"] is True))
        waved = sum(1 for c in rows if c["truth"] is False and c["says_holds"])
        print(f"  {right}/{len(rows):>3}  {100 * right / len(rows):>5.1f}%  "
              f"{waved} waved through   {scenario}")

    print("\nThis measured agreement only. It decided no pass and changed no check.")


# ------------------------------------------------------------------ cli

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    builder = sub.add_parser("build", help="walk references, run the oracle, emit a Jev request file")
    builder.add_argument("--out", type=Path, required=True, help="directory for requests.json and labels.json")
    builder.add_argument("--case", help="limit to one scenario id, for example test-spec/ui-rendered-checks")
    builder.add_argument("--model", default=MODEL, help=f"model id (default {MODEL})")

    scorer = sub.add_parser("score", help="report agreement, calibration and gate viability")
    scorer.add_argument("--dir", type=Path, required=True, help="the build directory")
    scorer.add_argument("--responses", type=Path, help="responses JSON (default <dir>/responses.json)")
    scorer.add_argument("--threshold", type=float, default=0.3,
                        help="escalate within this distance of 0.5 (default 0.3)")

    args = parser.parse_args()
    refuse_unless_opted_in()
    if args.command == "build":
        build(args.out, args.case, args.model)
    else:
        score(args.dir, args.responses, args.threshold)


if __name__ == "__main__":
    main()
