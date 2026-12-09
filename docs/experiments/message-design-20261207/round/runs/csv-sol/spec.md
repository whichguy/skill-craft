# Sales report specification

## Scope

A local operator supplies CSV paths to `python3 report.py FILE [FILE ...]` and consumes the JSON on stdout, diagnostics on stderr and the process status. The basis is the sales report request of 2026-12-08. Inputs remain read-only and aggregation state lasts only for the invocation.

## Requirements

### R-1 — Summarise valid sales (S1–S4, S7)

Read one or more CSV files with the supplied date, region, product, units and unit_price header. Count valid rows, total units by product and sum units times price globally and by region. Print a single JSON object with rows, revenue, by_region and by_product. Revenues are numeric and rounded to two decimal places after summing.

- Run the CLI with multiple files and assert the decoded keys and totals, successful status and empty stderr.
- A header-only invocation yields zero rows and revenue and empty group objects.
- Default dated 2026-12-08: half-cent ties round to even. Verify with fractional-cent rows in separate groups and after combining them.

### R-2 — Skip invalid rows (S3, S5)

Skip rows with mismatched column count, invalid non-negative integer units or invalid non-negative decimal price. Diagnose each on stderr in FILE:LINE format with a reason. Return 2 with the valid summary, or 0 with no diagnostics when all rows are valid.

- Supply short and long records, nonnumeric, negative and fractional units, and nonnumeric, negative and non-finite prices. Assert each diagnosis and that valid rows before and after the failures are counted.
- Default dated 2026-12-08: a quoted record spanning physical lines is identified by its starting line. Assert the reported starting line and the next record's line.

### R-3 — Handle file read failures (S6)

A read error produces stderr with the file and error, no traceback, no stdout and status 1. Verify with a missing file after a file that already produced an invalid-row diagnosis and valid data.

- Default dated 2026-12-08: input is UTF-8. A decoding failure is a read failure. Verify with invalid UTF-8 bytes.

### R-4 — Run with Python and unittest (S1, S8)

The CLI uses the Python 3 standard library. A repository-root `python3 -m unittest` run discovers and passes the subprocess tests above.

## Non-functional requirements

### NFR-1 — Scriptable terminal output

The CLI uses the required JSON and diagnostic formats without styling. Verify that stdout can be decoded directly by a JSON reader and that errors identify the file and, for row errors, the starting line. Graphical interface, network operation and performance targets are outside this local CLI contract.

## Retired

None.
