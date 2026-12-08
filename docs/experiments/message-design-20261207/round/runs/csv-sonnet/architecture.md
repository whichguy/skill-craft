# Architecture

## Stack
- Python 3 standard library (csv, decimal, json, argparse).

## Structure
- `report.py`: single script; `main(argv)` returns the exit code. `test_report.py`: unittest.

## Conventions
- Money is `decimal.Decimal` until JSON output.

## Interfaces and boundaries
- CLI contract: spec R-1 to R-4.

## Real-boundary checks
- All checks run locally against the real script as a subprocess (TC-1..TC-8); there is no remote target. Owner: the build run.

## Decisions
- AD-1: rows are streamed; the JSON is printed only after every file has been read, so an unreadable later file yields no stdout (R-3).

- AD-2: two files at the repository root, `report.py` (module `report`, public `main(argv=None) -> int`) and `test_report.py`; no package (alternative: a package, unneeded for one script). Card: GUIDES/platforms/python.md. No stored data. Status: accepted.
- AD-3: observability is the CLI's own stderr lines and exit code (spec NFR-1); no logging framework (alternative: `logging`, which adds format noise to the specified lines). Status: accepted.

## Superseded
- None.
