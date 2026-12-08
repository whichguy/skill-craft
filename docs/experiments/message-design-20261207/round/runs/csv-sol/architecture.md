# Architecture

## Stack

Python 3 standard library. The CLI uses argparse, csv, Decimal, Fraction and json. Tests use unittest and subprocess.

## Structure

`report.py` owns argument parsing, row validation, aggregation and output. `test_report.py` drives the command with temporary CSV files.

## Conventions

Keep the command entry point in report.py and exercise it through subprocess tests in test_report.py.

## Interfaces and boundaries

CSV files are opened read-only as UTF-8 with CSV newline handling. Stdout contains one JSON report when all files can be read. Stderr and status report failures.

## Decisions

### AD-1 — Exact revenue

Use standard-library Decimal for parsing and Fraction for exact accumulation. Round the final amounts to integer cents, then render numeric JSON amounts with two decimal places. Encode keys and unit counts with the JSON module.

### AD-2 — One aggregate per invocation

Stream rows and retain totals by region and product. Delay stdout until file processing finishes so a failed read suppresses the report.

## Real-boundary checks

Run `python3 -m unittest` from the repository root. TC-1 covers multi-file aggregation and TC-2 covers invalid rows. Each subprocess test uses isolated fixtures. Release verification repeats the suite against the returned candidate.

| Requirement | Case | Expected |
| --- | --- | --- |
| R-1, NFR-1 | Multiple files with overlapping keys and quoted fields | All totals match the CSV rows, valid JSON, empty stderr and status 0 |
| R-1 | Header-only file | Zero totals and empty maps |
| R-1 | Half-cent ties and a large precise total | Global and region values round once, JSON numeric cents stay exact |
| R-2 | Invalid rows mixed with valid rows | Only valid contributions, diagnostic filename and line, status 2 |
| R-2 | Multiline records | Starting physical line reported with the next record's line |
| R-3 | Missing file after mixed valid and invalid rows | Status 1 overrides status 2, empty stdout and no traceback |
| R-3 | Undecodable input | Status 1, empty stdout and no traceback |
| R-4 | Repository-root discovery | Tests discovered and pass using Python standard library |

## Superseded

None.
