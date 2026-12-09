# Why auto progress hubs from single-file test runs never stopped (2026-12-08)

**What was seen** (the caller's census of live processes, `evidence/leftover-processes-census.txt`, 15:16 PST): 14 auto hubs
(`shiploop_progress.py --serve --auto --lock-viewer --idle-timeout 1800.0`, started by `ensure_viewer()`, cwd `/`) from
test runs between 2026-11-30 and 2026-12-07 were still alive, on ports 41730 to 41745. Each ran from a package copy made
by `test/shiploop-consumer-delivery-cli.test.py`, `test/shiploop-auth-readiness.test.py`,
`test/shiploop-cross-run.test.py` or `test/shiploop-e2e-experiments.test.py`, and that copy was gone. `GET /` answered
200, `GET /api/runs` got an empty reply.

**Defect 1 (product).** `_auto_watchdog` in `serve_hub` (`skills/shiploop/scripts/shiploop_progress_serve.py`) calls
`server.get_runs_payload()` every 5 s; `_serve_with_wakeup` swallowed any exception from the tick. When the reading
always raises, no tick ever returns True and the hub never stops.

- The exception is `ModuleNotFoundError: No module named 'shiploop_hub_model'`, raised by the lazy imports at the top of
  `hub_runs_payload` once the package copy the hub runs from is deleted
  (`evidence/defect1-old-delete-before-first-reading.txt`).
- It needs the copy to be deleted before the hub's first reading: a module imported once stays in `sys.modules`. Deleted
  6 s after start (after one watchdog tick), every variant stopped on its own
  (`evidence/defect1-old-delete-after-first-reading.txt`). A test that ends within 5 s of its `init` deletes it first.
- Deleting the state home alone does not make the reading fail: it reads no runs and the hub stops by its 20 s
  `auto_grace` (variant `state` in both files). The FileNotFoundError guess is refuted.
- Unfixed, deleted before the first reading (variants `package` and `all`): still running 45 s after deletion with
  `--idle-timeout 8`, every `/api/runs` an empty reply.

The fix (the rule the calling session chose, as a routine choice between fixes): a tick whose reading raises counts as a tick with no activity. `last_activity` stays, so
the hub stops `idle_timeout` after the last change it read (or its start). With it, variants `package` and `all` stopped
10 s after start, at the second tick (`evidence/defect1-new-delete-before-first-reading.txt`). User hubs (no `--auto`)
have no watchdog and are unchanged; a promoted hub still returns before the reading.

Test: `AutoManagedViewerTests.test_auto_hub_that_cannot_read_its_runs_stops_after_idle_timeout` in
`test/shiploop-progress.test.py`, red on the unfixed module (both subtests time out at 20 s), green with the fix, and red
on a mutant that stops at the first unreadable tick (`evidence/defect1-test-red-green.txt`).

**Defect 2 (tests).** `test/run_suites.py` sets `SHIPLOOP_PROGRESS=off` for every suite, but `state_home.isolate()`, the
path of a file run alone, did not, so a single-file run's `init` started a real auto hub. Unfixed, one run of
`test/shiploop-consumer-delivery-cli.test.py` alone left exactly one: its `--state-home` and script folder were under
that run's own `TMPDIR`, both already deleted, `GET /` 200 (107,351 bytes), `/api/runs` empty reply, still alive at
51 s, then stopped by its pid. With `isolate()` setting `SHIPLOOP_PROGRESS=off`, the same run left no process
(`evidence/defect2-single-file-run.txt`). `StateHomeGuardTest.test_isolate_turns_the_progress_view_off_as_the_runner_does`
in `test/test-groups.test.py` is red at the unfixed `state_home.py` and green after
(`evidence/defect2-isolate-test-red-green.txt`).

## Files

- `repro_defect1.py`: `repro_defect1.py <worktree> <variant> <base-dir> [idle-timeout] [watch-seconds] [early|late]`.
  Copies `skills/shiploop` to `<base-dir>/relocated package`, makes an active run with that copy's `init` under a private
  `XDG_STATE_HOME`, starts the hub with `ensure_viewer()`'s command line (but the given `--idle-timeout`), deletes the
  run folder (`runs`), the state home (`state`), the package copy (`package`) or all three (`all`), and polls the hub
  and `GET /api/runs` every 5 s. It stops its own hub with SIGTERM if it is still running at the end.
- `evidence/`: outputs. `<scratch>` stands for the session's scratch folder.
