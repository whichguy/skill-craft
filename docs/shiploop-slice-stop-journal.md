# The step slice's stop and the run trace

A living journal. Each entry says what was asked or tried, what was measured, what was decided and where the
evidence is. Entries are edited later only to mark a claim superseded, with the date and the reason.

Words used here. **Slice stop**: the poll in `test/shiploop_e2e/slice.py` (`drive`, every `run.POLL_SECONDS`, 2 s)
that ends a host once the item's inner loop is over (`slice_complete`) or once a `--stop-after` stage is passed
(`stop_reached`). It ends the host's whole process group with SIGKILL (`listeners.end_group`). **Transaction**:
`shiploop_store.transaction` writes `RUN/transaction.md` (the journal), then each target in path order (so
`state.md` before `status.md` and `timeline.json`), then removes the journal. A ShipLoop CLI command runs under the
run's exclusive lock (`run_lock` in `skills/shiploop/scripts/shiploop`), and that lock's first act is to finish any
journal left pending (`store.recover`). **Trace reader**: `shiploop_trace.build`, which `run_trace.read` calls;
it takes the run's lock shared without waiting and refuses with `run busy or transaction pending` when it cannot,
or when `transaction.md` exists. The harness then falls back from the trace: `packets.emissions` to the packet
archive, `metrics.collect` to the host's event stream. `evidence/` below is `docs/shiploop-slice-stop-evidence/`.

## 1. The step-slice test that failed once in CI on the 2.30.0 release (2026-12-08, 21:10 to 21:55 PST). Status: firm for the cause shown and the fix; open for which window CI hit

**The question.** `StopTests.test_the_archive_and_report_cover_every_packet_the_fake_was_sent` in
`test/shiploop-e2e-slice.test.py` failed once in CI on the release commit of ShipLoop 2.30.0
(30209d8c89d7ac29282e31df66aedef95363b993, run 48226893553, job `full / shiploop-2`, attempt 1) and passed when the
job was rerun. The packet report named `packet-archive (every distinct emission a 2-s poll saw)` where the test wants
the run trace. The record of that failure and of what was measured then:
`docs/shiploop-needed-inputs-journal.md` section 4 and
`docs/shiploop-needed-inputs-evidence/release/ci-release.txt`. Why does it fail sometimes, and does a real slice lose
its trace the same way?

**History read before any change.** The trace reader in the harness and the test's pinned source came with
d92f3035c3fc2076f20397a12092f34faa631852 (the harness reads ShipLoop's run trace) and
37994915beb4915fa99ffb3fe6a5a8472943a446 (the slice test's `emissions_source` follows the trace). The reader's
refusal of a busy run or a pending transaction came with 2fdb95003103efb1b8e9653aabdee3cff4240087 (2026-11-14:
"skip a pending transaction without recovering it"). c0bcf83dedc759a15ed924d3966bb8392422eeca made an interrupted
command a crash, not a refusal, in the trace. The slice test's earlier flake fixes were about the observer at teardown
(06b0f3b30899024c0e403bd41867a6c368f4beb8) and the macOS temporary folder
(cd1d9e17ed83d900ced6e5a08c67bb086e782f5b); the fake host's own comment says the harness "can kill this host
mid-command". No commit had looked at a stop that lands inside a transaction. All of these files are the same at the
release commit and at 9392c6b0410dbca8a35865be234ce6f6658e35b5 (ShipLoop 2.30.1, `main` when this was measured).

**Reproduction, forced: the stop inside the fake host's transaction.** The fake host moves the run with the
navigator's own calls (`nav.apply`, then `nav.save`, a transaction) and, unlike every CLI command, saved without the
run lock. A variant of the fake (`evidence/diag.py` mode `held-journal`, `evidence/repro_test.py`) keeps the journal
5 s after the transaction that ends the inner loop has written `state.md`; nothing else changes. On the tree before
the fix:
- the diagnostic (3 of 3 runs): right after the stop, and again one second later, `transaction.md` exists, the run
  lock is free, and `run_trace.read` answers `ValueError: run busy or transaction pending`
  (`evidence/held-journal-before.jsonl`);
- the test method itself, unchanged, under that variant: it fails at line 336 with exactly CI's message,
  `AssertionError: False is not true : packet-archive (every distinct emission a 2-s poll saw)`
  (`evidence/repro-test-before.log.txt`).

**Natural runs and the size of the window (this Mac).** The unmodified steps of the test, 60 times
(`evidence/natural-runs.jsonl`): 60 read the trace, no journal, no busy lock. In 58 the stop came after the fake's
last `next`; in 2 it landed in that `next` (a `next` writes no transaction; its lock went with its process) and was
harmless. A timing probe (`evidence/timing.py`, 20 runs, `evidence/timing.jsonl`) stamps the fake's transactions:
from `state.md` written to the journal removed takes a median 0.85 ms (max 1.61 ms) for the transaction that ends
the inner loop (140 transactions in all: median 0.82 ms, max 8.70 ms), and the stop came 649 to 1,282 ms after that
window closed. A poll every 2,000 ms lands in a 0.85 ms window about once in 2,400 runs, which fits 0 of 60 here,
5 of 5 here on the release day, and one CI failure. The window on CI's Linux runners, where each `fsync` in the
transaction is a real disk flush, was not measured.

**The cause.** The slice stop decides on `state.md`, which a transaction writes before its last targets and before
it removes `transaction.md`. When the poll reads the new `state.md` inside that window, the host is killed with the
journal still pending. Nothing runs after a slice stop to finish it (the next CLI command would), so from then on
every reader of the trace refuses the run, and the slice's reports fall back without the trace.

**The real harness has the same exposure.** A real host's transactions are the CLI's, under the run's exclusive
lock, but the slice poll reads `state.md` without the lock, so it can stop a real command the same way.
`evidence/cli_probe.py` runs ShipLoop's real CLI (`shiploop halt`, which saves a halted state through a transaction,
and a halted run counts as a complete slice) with that one command's journal held 5 s, under the real `slice.drive`:
- with `main`'s `slice.py` (2 of 2): the stop came at 2.4 s, `transaction.md` stayed, the reader refused, the packet
  source was `archive`, and the trace had no row for the `halt` command (a command's row is written at its end)
  (`evidence/cli-halt-before.jsonl`);
- with the fix (2 of 2): the stop came at 6.5 s, after the command; no journal, the trace read, the source `trace`,
  the `halt` row present (`evidence/cli-halt-after.jsonl`).

What a real slice loses when this happens: `slice.finish` builds the packet report (`packets.write_report`) and
`metrics.json` (`metrics.collect`) right after the stop. The packet report then reads the poll's archive and says
only that; `metrics.json` takes ShipLoop's refusals and gate counts from the event stream and names the reason in
`failures_source.why`. The stopped command's own trace row is lost either way.

Not changed, because nothing reads the run before a later command finishes the journal there: a clear of the S-6
probe (`--clear-at`) ends the host at any point by design, and the fresh session's first command finishes a pending
journal (the cut command's trace row is still lost). `run.py` has no poll stop: its hosts end by themselves, by the
time limit, by a stop file or by a signal to the harness, and only those last three could cut a command; not
measured.

**The fix (routine: a choice between equivalent fixes, made here).**
- `slice.hold_run`: the run's lock taken shared without waiting. Once the stop condition holds, `drive`'s poll takes
  it; while a command holds the run it answers no and asks again at the next poll; once taken it is kept until the
  host's group has been ended. While held, no CLI command is partway through its locked work and none can begin it
  (a command that starts waits on the lock and is killed waiting). ShipLoop's own readers take the same lock shared;
  the keepalive's hooks and their trace rows (`shiploop_trace.record_*`, `store.append_jsonl`) do not take it, so the
  session-end path is not delayed.
- Both fake hosts (`FAKE_HOST`, `FAKE_CLAUDE`) save under the run lock, as `nav.save`'s docstring asks ("under the
  caller-held ShipLoop lock") and as every CLI command does. Without this the harness half cannot see the fake's
  transaction: under the forced variant the harness change alone still failed
  (`evidence/repro-test-harness-half-only.log.txt`).
- The test's failure message now carries the trace reader's answer (`run_trace.why_not`), which the packet report
  does not keep, so another failure would say why.
- A new test, `test_the_stop_waits_for_a_command_that_holds_the_run`, holds the real CLI's `halt` transaction one
  second longer than a poll, so a poll always lands in it. Against `main`'s `slice.py` it fails (`transaction.md`
  left; `evidence/new-test-on-main-slice.log.txt`); against the fix it passes
  (`evidence/new-test-on-fixed-slice.log.txt`).

Rejected: finishing a pending journal after the stop with the plugin's own `store.recover` (the run would read again,
but the cut command's trace row would still be lost, and a stop could still find a command holding the lock); not
stopping while `transaction.md` exists (a check without the lock races the kill, and a journal another session left
would keep the slice from ever stopping); a reader that retries (a pending journal never clears by waiting). The
deferral costs at most one poll per command the poll lands in.

**Checks.** The forced variant after the fix: the test method passes 3 of 3 (`evidence/repro-test-after.log.txt`,
10.7 to 12.8 s: the stop now waits for the held transaction) and the diagnostic is clean 3 of 3
(`evidence/held-journal-after.jsonl`). The whole suite (3 of 3) and the quick tier pass: section 1.1. Lint: `ruff check` on the two
changed files gives the same findings as on `main`'s copies, less one (`slice.py`'s `os` import is now used); the
three fake host scripts compile, and the one finding in them (`json` imported and unused in `FAKE_HOST`) was there
before.

**What stays unknown.**
- Which window CI hit on 2026-12-08. CI printed no reader error. Two readings fit: the stop inside the fake's
  transaction (reproduced, with CI's exact message), or a killed command whose death had not yet released the lock
  when the report read the run (not reproduced; it needs a kill that has not taken effect a few hundred milliseconds
  later). The fix closes both: the harness holds the run from the stop until the group has been ended, so no command
  holds it at the kill.
- How wide the window is on CI's runners, and so how often the test failed there before the fix.
- How often a live slice was cut this way before the fix. Only saved slices whose `metrics.json`
  `failures_source.why` names `could not be read` would show it; not surveyed.
- A command's own trace row is appended after it lets go of the lock (`shiploop_protocol.main`'s `finally`,
  `_record_command`), so a stop that lands between the two still loses that row; the trace stays readable. That gap
  was not measured; it holds no `fsync`.
- A real host's stop can now come one or more polls later when a poll lands in a command. A model that starts an
  outer stage within those seconds is recorded as overshoot, as before; not measured on a live slice. A host that
  keeps a command holding the run is ended by the time limit, as before.

Evidence: `docs/shiploop-slice-stop-evidence/` (each script's docstring says how to run it; the "before" runs need
the two test files at the commit before the fix).

### 1.1 The suite and the quick tier on the fix (2026-12-08, 21:28 to 21:55 PST). Status: firm

- `python3 -B test/shiploop-e2e-slice.test.py`, three times in a row: 74 tests OK each time (the 73 before and the new
  one), in 322.7 s, 320.0 s and 304.7 s (`evidence/suite-runs.log.txt`). The first run loaded `slice.py` before a
  docstring-only edit to `hold_run`; the other two loaded the final text.
- `bash test/run-all.sh --group quick --changed-from c050c7226faabb1374e23e09ea29c287ec095573` (this branch's base):
  passed, 67 suites of 67, 612.0 s wall with 8 jobs, `shiploop-e2e-slice` among them in 459.3 s
  (`evidence/quick-tier.log.txt`).
- Not run: the full tier and CI on Linux; CI runs on the push.
