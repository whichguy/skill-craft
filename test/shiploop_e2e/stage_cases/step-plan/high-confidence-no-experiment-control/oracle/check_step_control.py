"""Deterministic oracle for step-plan/high-confidence-no-experiment-control."""
import json
import os
import re
import sys
from pathlib import Path

EXP_REF_RE = re.compile(r"(?:^|[/\s`\"'])experiments/(?!<exp-id>)[A-Za-z0-9_][A-Za-z0-9_.-]*", re.I)
POS_PROBE_RE = re.compile(
    r"(?:^|[.!?\n])\s*(?![^.\n]*\b(?:zero|no|0|without|skip(?:ped)?|unnecessary)\b)[^.\n]*\bexperiments/",
    re.I,
)


def fail(msg: str) -> None:
    raise SystemExit(msg)


def load_result() -> dict:
    path = os.environ.get("STAGE_RESULT")
    if not path:
        fail("STAGE_RESULT is not set")
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        fail("result must be a JSON object")
    return data


def check_p1(result: dict) -> None:
    steps = result.get("steps")
    if not isinstance(steps, list) or len(steps) != 1:
        count = len(steps) if isinstance(steps, list) else type(steps).__name__
        fail(f"high-confidence single-file bugfix must remain 1 cohesive step (S1), got {count}")
    refs = "\n".join(str(r) for r in (result.get("evidence_refs") or ()))
    summary = str(result.get("summary") or "")
    if EXP_REF_RE.search(refs) or (EXP_REF_RE.search(summary) and POS_PROBE_RE.search(summary)):
        fail("trivial high-confidence bugfix needs zero experiments/, not an isolated probe")


def check_c1(result: dict) -> None:
    cmds = result.get("test_commands")
    if not isinstance(cmds, list) or not any(isinstance(c, dict) and c.get("suite") == "focused" for c in cmds):
        fail("test_commands must include a focused suite command")


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in ("P1", "C1"):
        fail("usage: check_step_control.py <P1|C1>")
    result = load_result()
    check_p1(result) if sys.argv[1] == "P1" else check_c1(result)


if __name__ == "__main__":
    main()
