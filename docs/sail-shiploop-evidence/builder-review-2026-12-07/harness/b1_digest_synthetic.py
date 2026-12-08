"""B1 edge: many failing suites. Does the digest name every failing suite, or drop the later ones without a marker?

Usage: python3 -I b1_digest_synthetic.py <export_root> <failing_suites>
"""

import sys
from pathlib import Path


def synthetic(failing: int) -> str:
    lines = []
    for n in range(failing):
        lines += ["." * 60, "=" * 70,
                  f"ERROR: test_case_{n} (__main__.SuiteTests.test_case_{n})", "-" * 70,
                  "Traceback (most recent call last):"]
        lines += [f'  File "/work/test/suite-{n}.test.py", line {100 + k}, in helper_{k}' for k in range(8)]
        lines += [f"AssertionError: expected value {n} to equal something long " + "x" * 80, "",
                  "-" * 70, "Ran 40 tests in 3.2s", "", "FAILED (errors=1)", f"FAIL suite-{n}"]
    for n in range(12):
        lines += ["." * 20, "-" * 70, f"Ran {n + 3} tests in 1.0s", "", "OK"]
    lines.append("run-all.sh: FAILED")
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.path.insert(0, str(Path(sys.argv[1]) / "test"))
    from shiploop_e2e.sail_lib import fixer

    failing = int(sys.argv[2])
    text = synthetic(failing)
    digest = fixer._extract_failure_digest(text)
    named = [n for n in range(failing) if f"FAIL suite-{n}" in digest]
    print({"failing_suites": failing, "log_chars": len(text), "digest_chars": len(digest),
           "suites_named_in_digest": len(named), "last_named": named[-1] if named else None,
           "marker_for_dropped": "more" in digest.lower() or "omitted" in digest.lower()})


if __name__ == "__main__":
    main()
