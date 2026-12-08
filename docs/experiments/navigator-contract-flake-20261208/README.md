# Why `test_init_refuses_force_and_non_dedicated_run_directories` failed when run on its own (2026-12-08)

Journal entry: [docs/local-validation-journal.md](../../local-validation-journal.md), round 8 (F31, F32).

**The test.** `CliBoundaryRegressionTests.test_init_refuses_force_and_non_dedicated_run_directories` in
`test/shiploop-navigator-contract.test.py`. It makes a run with a real `init`, completes its first action, deletes
`state.md`, takes a byte-for-byte listing of the run folder (`_listing`, which skips only `.lock`), runs a refused `init`
and a refused `next`, and asserts the listing is unchanged after each.

**The cause.** The successful `init` starts ShipLoop's detached progress observer for the run folder
(`shiploop_progress.ensure` from the `finally` of `shiploop_protocol`), and a viewer hub. The observer
(`shiploop_progress.py --run-dir <run> --watch --interval 2.0`) samples the folder every 2 seconds. On the first sample
after `state.md` is gone it publishes the error once: it rewrites `progress.html`, `progress-content.js`,
`progress-version.js`, `trace.html` and `trace-content.js` with `observation unavailable: [Errno 2] No such file or
directory: 'state.md'` (`observe`, its `except` branch). When that sample falls between the `before` listing and a
later one, the lists differ. The refused commands write nothing: they exit before `progress_ready` is set, so they never
reach progress code. A sample that began just before the unlink and wrote just after the `before` listing fails the test
the same way, with the completed run's page (`diag-sweep-default.txt`, delay 1.75 s). Whether the test passes depends only
on where the observer's 2-second clock falls against the test's own steps, which the machine's speed decides; on this
machine at this load it mostly fell inside.

The hermetic runner (`test/run_suites.py`) sets `SHIPLOOP_PROGRESS=off` for every suite ("Ordinary hermetic fixtures
must not leave per-run observers"), so under `test/run-all.sh` and CI no observer starts and the test passes. Only a
focused run, `python3 -B test/shiploop-navigator-contract.test.py ...`, got the default `watch`.

**The fix.** The test module sets `SHIPLOOP_PROGRESS=off` right after `state_home.isolate()`, as the runner does. No file
under `skills/` changes. The observer's error publication is designed product behaviour (`observe`: "One publication per
distinct failure shows it") and is left alone.

**Counts.** Before, unchanged, the test alone: 10 of 12 failed; the whole file: 1 failure in 136 tests. After the fix: 25 of
25 alone; 12 of 12 at the delays that had failed; the whole file 136 OK; no `shiploop_progress.py` process left. The two
mutants failed the fixed test 3 of 3 each.

## Files

- `diag_writer.py`: runs the test's own method in a subclass that records the time of every CLI call and listing, the
  files that changed between the listings the test compares, their modification times, whether they contain
  `observation unavailable`, the observer's status record and every process naming the test's temporary folders.
  `DIAG_DELAY=<seconds>` sleeps that long after `complete`, to move the test's steps against the observer's clock. Run
  from the repository root: `PYTHONPATH=test DIAG_DELAY=1.0 python3 -B docs/experiments/navigator-contract-flake-20261208/diag_writer.py .`
  The earlier version that wrote `diag-sweep-default.txt` printed only the two subtest comparisons ("after-listing 1/2");
  the version here prints all three comparisons by name. After the runs its three lint findings were cleared (an unused
  import, `check=False`, a `with` for the null stream); it behaves the same.
- `mutate.py`: makes a refused `next` (argument `next`) or a refused `init` of the deleted-state run (argument `init`) write
  `progress.html` into the run folder, to check that the fixed test still catches a real write of the file the observer
  writes. Undo with `git checkout -- skills/shiploop/scripts/shiploop_protocol.py`.
- `evidence/before-alone.txt`: the test alone 12 times on the unchanged commit: 10 failed.
- `evidence/before-failure-example.txt`: one failing run's whole output.
- `evidence/ablation-alone.txt`: 10 runs with `SHIPLOOP_VIEWER=off` and 10 with `SHIPLOOP_PROGRESS=off`, unchanged commit.
- `evidence/diag-sweep-default.txt`: `diag_writer.py`, observer and hub on, delays 0.25 to 1.75 s, 2 runs each.
- `evidence/diag-sweep-viewer-off.txt`: the same with `SHIPLOOP_VIEWER=off` at three delays: only the observer runs, and it
  still fails the test (3 of 6).
- `evidence/wholefile-before.txt`, `evidence/wholefile-after.txt`: the whole file once on each tree, and the one leftover
  observer found after the first (this session's own diagnostic run's, stopped by pid).
- `evidence/after-alone.txt`: the fixed test alone 25 times.
- `evidence/diag-sweep-after-fix.txt`: `diag_writer.py` on the fixed tree at the delays that had failed.
- `evidence/mutation.txt`: the two mutants against the fixed test.
