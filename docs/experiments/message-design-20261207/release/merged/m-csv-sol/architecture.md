# Architecture

## Stack

Python 3 standard library.

## Structure

`report.py` owns CSV reading, record validation, aggregation and JSON output. `test_report.py` verifies the command as a subprocess using temporary inputs.

## Conventions

Use PEP 8 names and descriptive unittest cases. Keep diagnostics on stderr and write the report once.

## Interfaces and boundaries

The process consumes local UTF-8 CSV paths in argument order. It emits JSON and status 0 or 2 after all readable inputs, or stderr and status 1 for fatal read failures.

### Messages

| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
| --- | --- | --- | --- | --- | --- | --- |
| CSV report invocation | Local command | Caller -> report.py | Process arguments and streams | R-1, R-2, R-3, R-4 | Status and streams describe this invocation | A new invocation computes from its inputs again |

## Real-boundary checks

| Requirement | Executable check | Due |
| --- | --- | --- |
| R-1 | Multiple input files with quoted groups and a header-only file | `test_report.py`, rerun at release verification |
| R-2 | Parsed JSON aggregates, exact cent ties and zero output | `test_report.py`, rerun at release verification |
| R-3 | Invalid counts and numbers with exact source locations and status 2 | `test_report.py`, rerun at release verification |
| R-4 | Missing and undecodable input after prior readable input, with empty stdout | `test_report.py`, rerun at release verification |
| R-5 | Discover all contract cases with `python3 -m unittest` | `test_report.py`, rerun at release verification |

## Decisions

### AD-1 Process checks

Use subprocess tests because streams and exit codes are part of the contract.

### AD-2 Money

Accumulate exact rational values and round to integer cents only when rendering. This preserves fractional-cent contributions and avoids binary floats.

### AD-3 Local input and state

The root report module owns invocation-local counts and exact aggregates. Local CSV paths are read one at a time. The command writes no persistent state. See ShipLoop's Python and CLI platform guides.

### AD-4 Diagnostics

The terminal caller reads filename and starting physical line for skipped records on stderr, and filename and read error for fatal failures. Stdout remains the JSON data channel.

## Superseded

No prior decisions.
