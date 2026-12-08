# report.py: sales record summariser

Basis for all entries: the user's request of 2026-12-08 unless marked "default 2026-12-08". Surface for all: a shell user running `python3 report.py FILE [FILE ...]`; confirmed by unittest tests that run the script and read stdout, stderr and the exit code (`python3 -m unittest`).

Sample S (`s.csv`), used below:

```
date,region,product,units,unit_price
2026-01-01,north,apple,3,0.50
2026-01-02,south,pear,2,1.25
2026-01-03,north,pear,1,1.005
```

## Requirements

### R-1 Summary output
For one or more files, stdout is exactly one JSON object with keys `rows`, `revenue`, `by_region`, `by_product`, combined across all files; Python 3, standard library only.
- Positive: `report.py s.csv` prints `{"rows": 3, "revenue": 5.01, "by_region": {"north": 2.51, "south": 2.5}, "by_product": {"apple": 3, "pear": 3}}`, stderr empty, exit 0.
- Boundary: money is exact decimal arithmetic rounded once at output, half up (default 2026-12-08): 1.005 gives 1.01; each region is rounded on its own, so region values may not add up to `revenue`.
- Boundary: `report.py s.csv s.csv` gives rows 6, revenue 10.01 (exact total 10.010).
- Failure: n/a: covered by R-2 and R-3.
- No FILE (default 2026-12-08): a usage message on stderr, nothing on stdout, exit 2. (W1/S1)

### R-2 Invalid rows
A row with a column count other than 5, or non-numeric or negative `units` or `unit_price`, is skipped, reported on stderr as `FILE:LINE: <reason>` (FILE as given; header is line 1), and the exit code is 2; valid rows are still summarised.
- Positive: line 2 `d,n,p,-1,2` gives `x.csv:2: negative units`; `d,n,p,1,abc` gives `non-numeric unit_price`; `d,n,p,1` gives `expected 5 columns, got 4`.
- Numeric spellings (default 2026-12-08): surrounding spaces ignored; units is digits only (`1.5` is non-numeric); unit_price is digits with an optional fraction (`2`, `2.`, `.5`); `1e3`, `+1`, `nan`, `inf`, empty are non-numeric; `-` followed by a valid spelling is negative.
- Boundary (default 2026-12-08): a blank line is reported as `expected 5 columns, got 0`; a quoted record spanning lines is reported at its first line.
- Size (default 2026-12-08): a `units` or `unit_price` with more than 15 digits is reported as `too large units` / `too large unit_price` and skipped, so no input can crash the tool or print a non-JSON number. Example: units `1000000000000000` (16 digits) is rejected; `999999999999999` is accepted.
- Example for the multi-line rule: lines 2-3 `d,"a` / `b",p,x,1` give `x.csv:2: non-numeric units`.
- Failure: a row with several faults is reported once (first fault: columns, units, unit_price).

### R-3 Unreadable file
A file that cannot be read prints an error naming the file on stderr, no traceback, nothing on stdout, exit 1, even if other files are fine.
- Positive: `report.py s.csv missing.csv` gives empty stdout, stderr containing `missing.csv`, no `Traceback`, exit 1.
- Boundary (default 2026-12-08): a directory, non-UTF-8 content, or malformed CSV (unterminated quote) counts as unreadable; a UTF-8 byte order mark is accepted.
- Failure: exit 1 takes precedence over exit 2.

### R-4 Header
A file with only a header contributes nothing.
- Positive: a header-only file alone gives `{"rows": 0, "revenue": 0.0, "by_region": {}, "by_product": {}}`, exit 0.
- Failure (default 2026-12-08): a first line other than `date,region,product,units,unit_price` (including an empty file) is reported as `FILE:1: expected header date,region,product,units,unit_price`, none of that file's rows are counted, exit 2.
- Boundary: n/a: covered above.

### R-5 Tests
unittest tests covering R-1 to R-4 run with `python3 -m unittest` from the repository root.
- Positive: the command exits 0, and each Positive, Boundary, Failure, Size and Numeric-spelling statement of R-1 to R-4 has a test asserting its stated stdout, stderr and exit code. Failure and boundary: n/a.

## Non-functional requirements
- NFR-1 Diagnosability: every rejected row or file is named on stderr (R-2, R-3, R-4). Performance, security and concurrency bounds: excluded, local single-user filter with no stated bound. No user interface beyond JSON and stderr lines; no state or personal data kept.
