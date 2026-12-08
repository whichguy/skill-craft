# Environment

## Targets and runtimes

Local Python 3 CLI using the standard library. This constraint comes from the sales report request. The Python and CLI package guides apply.

## Commands

Run `python3 report.py FILE [FILE ...]` and verify with `python3 -m unittest` from the repository root.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_report
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest
```

## Skills

ShipLoop manages local delivery. The initial Git tree contains no repository-local skills.

## Harnesses and suites

Unittest discovers CLI tests in `test_report.py`. Tests use temporary CSV files and a Python subprocess.

The system check reuses the full subprocess suite on the assembled CLI. It covers R-1 through R-4 at the command boundary. Delivery repeats it on a clean copy of the returned candidate.

## ID convention

The living specification uses R-numbered requirements. TC-1 labels multi-file aggregation and TC-2 labels invalid-row diagnostics in unittest's verbose output. Other test methods describe the behaviour they exercise.

## Access and accounts

The CLI needs read access to the supplied local files. No services or accounts are involved.

## Platform facts

The starting Git tree has no inherited code conventions or reusable modules. Observability in place: none found (checked: initial tracked tree). The CLI exposes diagnostics through stderr and process status.

## Release and promotion

Delivery is the local source checkout. The starting tree contains no CI or deployment workflows, and there is no configured Git remote.

Run the full subprocess suite in the candidate, review ShipLoop's return plan, and apply the guarded return to the original checkout. Verify the returned tree with the same suite in a clean copy. No migration or service setup is required.

For this initial fast-forward, before any later commits, the rollback command from the repository root is `git reset --keep 75734cdaed9196b6769f854bcf57f3b981ea3fcb`. If later commits must be preserved, reverse the delivered patch over `docs/shiploop`, `report.py` and `test_report.py` using the original run branch and review the resulting working tree. For forward repair, prepare a scoped fix and repeat the candidate and returned-tree checks.
