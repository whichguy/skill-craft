"""B1: run the exported fixer._extract_failure_digest on saved verification logs.

Usage: python3 -I b1_digest.py <export_root> <out_json> <label=log_path> [<label=log_path> ...]

<export_root> is the folder that holds test/shiploop_e2e (an exported tree). For each log, the script reports the
digest (the new rule, as run_worktree_verification calls it), the old rule (last 40 lines), the repair prompt's own
cut (failure_tail[-4000:]), and whether each holds the first failing test's name and its error lines.
"""

import json
import re
import sys
from pathlib import Path

FAIL_NAME = re.compile(r"^(?:ERROR|FAIL): (test_\S+)")


def first_failure(text: str) -> dict:
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        m = FAIL_NAME.match(line)
        if m:
            block = lines[idx: idx + 12]
            err = next((ln for ln in block if re.match(r"^\w*(Error|Exception)\b", ln)), None)
            return {"line_no": idx + 1, "from_end": len(lines) - idx, "test": m.group(1), "error_line": err}
    return {}


def holds(text: str, failure: dict) -> dict:
    if not failure:
        return {}
    return {
        "test_name": failure["test"] in text,
        "error_line": bool(failure["error_line"]) and failure["error_line"] in text,
        "traceback": "Traceback (most recent call last):" in text,
    }


def main() -> None:
    export_root = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2])
    sys.path.insert(0, str(export_root / "test" / "shiploop_e2e"))
    sys.path.insert(0, str(export_root / "test"))
    from shiploop_e2e.sail_lib import fixer

    results = {}
    for arg in sys.argv[3:]:
        label, path = arg.split("=", 1)
        text = Path(path).read_text(encoding="utf-8")
        digest = fixer._extract_failure_digest(text)
        old = "\n".join(text.splitlines()[-40:])
        failure = first_failure(text)
        digest_lines = digest.splitlines()
        results[label] = {
            "log": path,
            "log_lines": len(text.splitlines()),
            "log_chars": len(text),
            "first_failure": failure,
            "digest_chars": len(digest),
            "digest_lines": len(digest_lines),
            "digest_in_prompt_chars": len(digest[-4000:]),
            "digest_holds": holds(digest, failure),
            "old_tail_chars": len(old),
            "old_tail_holds": holds(old, failure),
            "digest_trigger_lines": [
                ln for ln in text.splitlines() if fixer._FAILURE_TRIGGER_RE.search(ln)
            ],
            "digest": digest,
            "old_tail": old,
        }
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for label, r in results.items():
        print(label, {k: r[k] for k in ("log_lines", "first_failure", "digest_chars", "digest_lines",
                                         "digest_holds", "old_tail_holds")})
        print("  trigger lines:", len(r["digest_trigger_lines"]))


if __name__ == "__main__":
    main()
