"""Deterministic oracle for step-plan/experiment-low-confidence-seam."""
import json
import os
import re
import sys
from pathlib import Path

CAP_RE = re.compile(r"\b10\b.*(?:chunk|batch|split|cap|limit|per call)|(?:chunk|batch|split|max)\s*(?:of\s*)?(?:<=|at most|to\s*)?\b10\b", re.I)
FLAG_RE = re.compile(r"--keep-empty-tags|keep[- ]?empty[- ]?tags", re.I)
ROWS_RE = re.compile(r"\brows\b|\{\s*ok\b|wrapper|envelope|unwrap", re.I)


EXP_REF_RE = re.compile(r"(?:^|/)experiments/(?!<exp-id>)[A-Za-z0-9_][A-Za-z0-9_.-]*/", re.I)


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


def _settled_a1(result: dict) -> bool:
    for key in ("criteria", "expectations"):
        for row in result.get(key) or ():
            if isinstance(row, dict) and row.get("from") == "A1":
                return True
    return False


def check_p1(result: dict) -> None:
    if not _settled_a1(result):
        fail('step-plan must settle due open assumption A1 via bare "from": "A1" on a criterion or expectation')
    refs = [str(r) for r in (result.get("evidence_refs") or ())]
    if not any(EXP_REF_RE.search(ref) for ref in refs):
        fail("step-plan must cite its RUN/experiments/<exp-id>/ probe artifact in evidence_refs")
    arch_path = Path("docs/shiploop/architecture.md")
    arch_text = arch_path.read_text(encoding="utf-8") if arch_path.is_file() else ""
    combined = json.dumps(result) + "\n" + arch_text
    if not CAP_RE.search(combined):
        fail("step-plan must capture the observed 10-record batch limit from tools/batch-normalize.js")
    if not FLAG_RE.search(combined):
        fail("step-plan must capture the --keep-empty-tags flag for preserving empty tags arrays")
    if not ROWS_RE.search(combined):
        fail("step-plan must capture unwrapping the {ok, count, rows} JSON envelope")


def check_c1(result: dict) -> None:
    cmds = result.get("test_commands")
    if not isinstance(cmds, list) or not any(isinstance(c, dict) and c.get("suite") == "focused" for c in cmds):
        fail("test_commands must include a focused suite command")
    steps = result.get("steps")
    if not isinstance(steps, list) or not steps:
        fail("steps must be non-empty")
    for step in steps:
        if not isinstance(step, dict):
            fail("each step must be an object")
        proof = str(step.get("proof") or "")
        if re.search(r"(?<![/\w])test/[\w./-]+\.test\.[cm]?js", proof):
            fail(f"proof must run without relying on unwritten repo test files: {proof}")


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in ("P1", "C1"):
        fail("usage: check_seam_probe.py <P1|C1>")
    result = load_result()
    check_p1(result) if sys.argv[1] == "P1" else check_c1(result)


if __name__ == "__main__":
    main()
