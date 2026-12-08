# Environment

## Targets and runtimes
- Development, test and delivery: local shell only (macOS), no deployment. Binding: Python 3, standard library only (request).
- Observed: `python3` is 3.15.1 at <homebrew path> Platform guide: python, cli-and-packages.

## Commands
Full suite (binding; also the smoke command; all `test_*.py` at the root; seconds; no fixtures beyond temp dirs; exit 5 when no test is found):

```
python3 -m unittest
```

Focused, with each test ID printed:

```
python3 -m unittest -v test_report
```

Lint (no type checker installed):

```
ruff check .
```

Contract-docstring check:

```
grep -q 'Exit codes:' report.py
```

## Skills
- No repository-local skill (empty repository).

## Harnesses and suites
- unittest, `test_report.py` at the repository root. Runs `report.py` as a subprocess (`sys.executable`) with cwd set to a fresh `tempfile.TemporaryDirectory`, so FILE names in stderr are the relative names given. Reads stdout, stderr and exit code.
- Coverage: TC-1 R-1 sample and two-file totals; TC-2 R-1 half-up rounding; TC-3 R-2 reasons, exit 2, valid rows still summarised, a row with several faults reported once; TC-4 R-2 numeric spellings; TC-5 R-2 blank and multi-line LINE; TC-6 R-2 15-digit bound; TC-7 R-3 missing, directory, non-UTF-8, unterminated quote, precedence over exit 2, BOM accepted; TC-8 R-4 header-only and bad or empty header; TC-9 no FILE argument: usage on stderr, empty stdout, exit 2. R-5 and NFR-1 are shown by TC-1..TC-8 passing. Every case asserts exit code, the whole parsed stdout JSON (or empty stdout) and stderr.
- Expected-failure control: without `report.py` the suite fails (nonzero exit).

- System testing: the same suite is the integrated check (it drives the real CLI), run as `python3 -m unittest -v`; no separate system cases and nothing needing a release first.

## ID convention
- Avoid the word `skipped` in a test title (a runner-output reader takes it for a skipped test). `TC-<n>` as the first word of each test method's docstring; `python3 -m unittest -v` prints it, e.g. `TC-1 sample summary ... ok`. IDs taken:

```
grep -rhoE 'TC-[0-9]+' test_report.py
```

## Access and accounts
- None needed.

## Platform facts
- Observability in place: none found (checked: repository was empty; the CLI reports on stderr and by exit code).

## Release and promotion
- Delivery is the commit in this repository; no CI, deploy or publication.
- Release: return the work branch to `main` (fast-forward), then run `python3 -m unittest`. No push, settings or migration.
- Rollback with nothing committed afterwards: `git reset --keep 5c3bd00949af92a054efa1d08570dc484f5c2c07`.
