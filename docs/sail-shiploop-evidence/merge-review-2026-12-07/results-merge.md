# Review of the merged Sail engine (sail-shiploop 1.2.0)

Who: an Opus worker for the reviewing session. When: Mon 2026-12-07, 15:57 to about 16:15 PST (`date`).
No model session, voyage or ShipLoop run was started. Nothing in the canonical checkout was changed.

Commits:

- merge `14bfac4ff6e8281f9aa946093a6b87fd5e4208e3`, parents `b8a9a414ff5fa6934e977497a12df68fbabb0e84` (local
  line) and `87cf3e399439f4b5e2d689e7bc52c59979c9f9f0` (release of 1.1.0, fix `7f5f75da9a9df069c537a440ee0e9b0717051da9`);
- release `53ce0ee63aac9864fcfb25447d2ab7e7d3e7c127` (sail-shiploop 1.2.0). Between the merge and the release
  nothing under `test/shiploop_e2e/` or `skills/sail-shiploop/` changed except the `version:` line of `SKILL.md`.

Scratch folder: `/private/tmp/claude-501/s/574173668006/scratchpad/mreview-fdd2bb/` (`merged/`, `p1/` = local
line, `p2/` = 1.1.0, `merged-git/` = a copy of `merged/` with `git init` and one commit, `tmp/` for the probes).

Commands (`R` = the canonical checkout, `S` = the scratch folder, `E` = this folder):

```
git -C R log -1 --format=%B 14bfac4ff…            # the merge's message
git -C R show --remerge-diff 14bfac4ff… -- <path>  # how each conflict was resolved
git -C R archive 53ce0ee63… | tar -x -C S/merged   # likewise b8a9a414f… -> S/p1, 87cf3e399… -> S/p2
cd S/merged && python3 -B test/shiploop-e2e-sail.test.py -v          # suite-export-run1.txt
cd S/merged && python3 -B test/shiploop-e2e-sail.test.py             # suite-export-run2.txt
cd S/merged-git && python3 -B test/shiploop-e2e-sail.test.py         # suite-gitinit-copy-run3.txt
python3 -B E/probe_merge.py S/merged S/tmp --saved-state ~/e2e-runs/sail-pass-20261202-135838/voyage-state.json
python3 -B E/probe_merge.py S/p2 S/tmp a1 a3 d f c1                  # same scenarios on 1.1.0
python3 -B E/probe_merge.py S/p1 S/tmp a1 a3 d f c1                  # same scenarios on the local line
```

Files here: `probe_merge.py` (passes `ruff check`, default rules and `--isolated`), its three outputs
`probe-output-*.txt`, and the three suite outputs `suite-*.txt`.

## 1. The resolution laid out before the merge

From `review-2026-12-06/engine-lines-compared.md`, section Q2 (O = 1.1.0, L = local line):

| Region | Laid-out resolution |
| --- | --- |
| `VOYAGE.md`, `--resume` bullet | O's text, adjusted to the agreed resume design, plus L's dossier bullet |
| `voyage.py` R1, setup before the rung loop | O's marker and rollback for in-progress fixes; L's `_apply_pending_fix` for `fix: null`; drop the "merge happened" bypass; one key name; the trivial case is an owner decision |
| R2, cycle body | O's `_run_and_assess_cycle` with L's additions (dossier, `open_defects`, `pre_fix_sha`) moved into it |
| R3, trivial branch | L's helper as the single fix path, with O's `_begin_fix` (stop check and marker) inside it, and the rung set PASS before the trivial fix |
| R4, material branch | As R3 |
| Clean-merging but wrong together | `_begin_fix` must be reachable from L's module-level helper; one attempt key instead of `record_ids` / `learning_records`; O's "When a voyage halts" table to be corrected (trivial drop, `HALT_CONFIRMATION_FAILED`, the two new halts); `SKILL.md` resume row beside L's text |

## 2. What the merge did, region by region

| Region | What the merge did | Against the layout |
| --- | --- | --- |
| `VOYAGE.md` `--resume` bullet | O's text, extended with "or was rolled back after interruption" and "or resolves via synced `main`"; L's dossier bullet kept | Same |
| `VOYAGE.md` "When a voyage halts" | Dropped "a trivial fix that had not started is dropped"; rewrote `HALT_MAX_TOTAL_FIXES`, `HALT_NO_COMMIT`, `HALT_CONFIRMATION_FAILED`; added `HALT_DIRTY_WORKTREE_RESUME` and `HALT_HOLISTIC_FINDINGS` | Differs in one row: `HALT_VERIFICATION_RED` still says "Rejected trivial fix: the rung is already `PASS`, so it advances". The code no longer does that (scenario f) |
| R1 setup | `_roll_back_interrupted_fix` runs for every rung after `recover_withheld` and before `sync_worktree_from_ref`; it now also writes `attempt["pre_fix_sha"]`. Then L's pending branch in `run_voyage` (`args.resume`, `fix is None`, valid triage, NON_TRIVIAL or TRIVIAL) with the `HALT_DIRTY_WORKTREE_RESUME` guard and a `RESUMED_TRIAGE` banner, calling `_apply_pending_fix` | Differs on three points. The "merge happened" bypass (`synced_merged`) is kept. Both keys are written (`record_ids` and `learning_records`) and read with a fallback, not one name. An interrupted trivial fix is re-applied (L's choice); the merge message records no owner decision for it |
| R2 cycle body | `_run_and_assess_cycle` (O's helper) now holds the dossier, pre-judge `signal_accounting` / parity gating in `_assess_run`, `open_defects`, `pre_fix_sha` | Same |
| R3 trivial branch | `_apply_pending_fix` is the single path; `_begin_fix` moved to module level (takes `state`, `stop_event`) and is called inside it before `fix_fn` | Same, except the rung is set PASS only after the fix succeeds, not before it. Laid-out point not addressed |
| R4 material branch | `_apply_pending_fix`, `_begin_fix` before `fix_fn` | Same |
| `SKILL.md` | Resume row: "roll back an unfinished fix, then sync … a judged cycle whose material fix never started goes straight to that fix". Version 1.2.0 from the release | Mostly same; the row does not mention the trivial case, which the code now re-applies |
| `report.py`, the test file | Merged without conflict | Region not in the layout; tests of both lines kept (31) |

Other files: the remerge diff shows conflicts only in `voyage.py` and `VOYAGE.md`.

## 3. The test file

Before running it: every `run_voyage` call passes fake `run_subprocess_fn`, review, judge and fix functions and fake
Hub functions (the one call without Hub fakes stops in the hosted preflight, before the Hub). Delivery tests run
the fake `scripts/*.py` of a temporary repository. `fixer.apply_fix_cycle` is called with fake improver and
verification. All repositories and campaigns are under `tempfile.TemporaryDirectory`. One test,
`test_unmocked_package_build_helpers_handle_absent_and_existing_dest`, runs the tree's own
`scripts/build-packages.py` into a temporary folder. No host CLI is started.

Results:

| Run | Where | Result | Time |
| --- | --- | --- | --- |
| 1 | `S/merged` (git archive export) | 31 run, 30 pass, 1 error | 11.9 s (real 12.5 s) |
| 2 | `S/merged` again | same error | real 11.9 s |
| 3 | `S/merged-git` (the export with `git init` and one commit) | 31 of 31 pass | real 25.5 s |

The error is `test_unmocked_package_build_helpers_handle_absent_and_existing_dest`: `build-packages.py` runs
`git ls-files` and fails with 128 in a folder that is not a git repository. It is caused by the export, not by the
merge; run 3 shows the test passes in a repository. The merge message's "31 tests OK" agrees with run 3.

Which tests cover what:

| Behaviour | Test(s) |
| --- | --- |
| 1.1.0 (1): resume continues from the recorded triage | `test_resume_applies_recorded_nontrivial_triage_without_rerunning_cycle` |
| 1.1.0 (2): a fix cut short is rolled back before the sync | `test_resume_rolls_back_interrupted_fix_before_sync_and_reapplies_it` (material fix, main moved); `test_report_shows_interrupted_fix_rollback` (the report) |
| 1.1.0 (3): no fix starts after a stop signal | `test_signal_during_assessment_halts_before_starting_fix` |
| Local: pending material fix with `fix: null` | `test_resume_pending_fix_recovery_sync_resolution_and_dirty_halt`, Case A |
| Local: `resolved_by_sync` | same test, Case B |
| Local: `HALT_DIRTY_WORKTREE_RESUME` | same test, Case C (a state with a made-up `pre_fix_sha`) |
| Local: pending trivial fix re-applied, then the smoke | same test, Case D |
| Local: pre-judge gating, dossier | `test_prejudge_retry_blocks_incomplete_accounting_and_halts_on_exhaustion`, `test_dossier_3_tier_signals_and_zero_false_positives` |
| Local: closing audit | `test_confirmation_smoke_triage_failure_and_holistic_scorecard_and_seal` |

Not covered by any test: an interrupted trivial fix rolled back and re-applied; the state-save gap after a trivial
fix; resume after a rejected trivial fix; a resume where both recoveries could act on one fix. The probe covers them.

## 4. Scenarios on the merged engine

The probe (`probe_merge.py`) uses the test file's own `_init_temp_repo`, `_make_v2_review`, `_make_verdict` and
`_sample_args`, fake runs that pass, a fake reviewer that reports the findings named per run, a judge that marks
them supported (`implement` for material, `defer` for minor), and a fix that commits. A crash of the improver is
a fix function that commits a partial change, leaves an uncommitted edit and a `fix-plan.md`, then raises. A
SIGKILL is a launcher that copies `voyage-state.json`, raises, after which the probe puts the copy back (so the
`finally` save is undone). Same scenarios were run on both parents for comparison.

### a. An improver cut short, then `--resume`

What the merged code does, in order: `recover_withheld`; `_roll_back_interrupted_fix` for every rung (finds
`fix.status == "in_progress"`, pins the work at `refs/shiploop-sail/<id>/<case>-interrupted-c<n>`, saves the patch
and the dead session's stage under `interrupted-fix/`, `reset --hard` and `clean` to the marker's `pre_fix_sha`,
sets `fix = None` and `attempt["pre_fix_sha"]` to the same commit); then `sync_worktree_from_ref`; then, in the
rung loop, L's pending branch: `fix is None`, so it compares `HEAD` with `pre_fix_sha`. After the rollback they are
equal (no merge) or the sync merged (the guard is skipped), so the dirty guard cannot fire on a fix that carried
the marker. Then `RESUMED_TRIAGE` and `_apply_pending_fix`, which calls `_begin_fix` (new marker) and the
improver once.

Seen (`probe-output-merged-53ce0ee63.txt`, a1 to a4):

| Fix | Main | Merged engine | 1.1.0 | Local line |
| --- | --- | --- | --- | --- |
| trivial | unchanged | `ROLLED_BACK`, `RESUMED_TRIAGE`, one fix from the pre-fix commit, smoke, PASS | rolled back, fix dropped, PASS | `HALT_DIRTY_WORKTREE_RESUME`, partial commit kept |
| trivial | moved | `ROLLED_BACK`, `SYNCED`, one fix on the merge, PASS | (not run) | (not run) |
| material | unchanged | `ROLLED_BACK`, `RESUMED_TRIAGE`, one fix, c2 launched, PASS | same | `HALT_DIRTY_WORKTREE_RESUME` |
| material | moved | `ROLLED_BACK`, `SYNCED`, one fix on the merge, c2, PASS | same (1.1.0's own test; not rerun here) | (12-06 survey: fix re-run on top of the partial work) |

In every merged case the partial commit is not reachable from `HEAD`, the re-applied fix found no stale
`fix-plan.md`, `total_fixes` is 1, and the attempt keeps `interrupted_fix`. One fix is rolled back once and
applied once: by design for a material fix (1.1.0 does the same); for a trivial fix this replaces 1.1.0's drop.

Old state files (a voyage of the local line cut short in its improver has `fix: null` and no marker), probe aL1
to aL3: improver committed, main unchanged: `HALT_DIRTY_WORKTREE_RESUME`, which only a person can clear. Improver
committed, main moved: the bypass skips the guard, and the fix runs again on top of the partial commit, with the
dead session's `fix-plan.md` still in place (`stale_plan`); the partial commit ends up in the branch. Improver
left only an uncommitted edit: the fix runs on a dirty worktree with the stale plan. None of the four saved
voyages under `~/e2e-runs` is in that state (all are PASS or `HALT_VERIFICATION_RED`), and no `sail.py` runs now.

Verdict: **kept** for any fix started by 1.1.0 or 1.2.0. For a state written by the local line before the merge,
the 12-06 defect (the bypass) remains: **handled twice** (partial work kept, fix run on top of it). No saved
voyage is affected.

### b. A halt after triage was recorded, then `--resume`

`_run_and_assess_cycle` builds the dossier, gates the review on `signal_accounting_valid` and
`legacy_discovery_parity_valid` before the judge, triages, records the attempt (with `dossier`, `triage`,
`pre_fix_sha`, both id keys, `fix: null`) and saves. `HALT_MAX_CYCLES` then comes from `_apply_pending_fix`
before `_begin_fix`. On resume the pending branch sees `fix: null` and goes to `_apply_pending_fix` with the
recorded triage; the cycle is not launched or reviewed again.

Seen (scenario b): first run `HALT_MAX_CYCLES`; resume with a higher cap: `RESUMED_TRIAGE: hello-c1: fixing 2
recorded finding(s)`, launches `hello-c1` (first run) then `hello-c2` only, reviews `hello-c1` then `hello-c2`
only, `open_defects` D-A and D-B `verified` at cycle 2, PASS. The real-case check of section 5 shows the same on
the third voyage's state, which has no dossier and no `record_ids`.

Verdict: **kept**. The pre-judge gating and the dossier belong to the recorded cycle and are not repeated.

### c. A stop signal between triage and the fix

`_on_signal` sets `stop_event`. `_apply_pending_fix` checks the caps, then `_begin_fix` sees the event, sets
`HALT_INTERRUPTED` / "interrupted by signal" and returns False before any marker or improver. `finally` saves.

Seen (c1, SIGINT inside the reviewer): no fix started; state `HALT_INTERRUPTED`, "interrupted by signal"; the
attempt is recorded with its triage, dossier and `fix: null`; the resume applies the recorded fix without a
second review of c1. On the local line the same input started an improver after the signal (Finding 6).

Also seen (c2, SIGINT during the run): the reviewer and judge are still called after the signal, then the halt
comes before the fix. 1.1.0 does the same (its `_run_and_assess_cycle` has no check after the run either).

Verdict: **kept**. Recorded: status, stop reason, the attempt with triage and `fix: null`.

### d. A trivial fix, then the next launch

The trivial branch of `_apply_pending_fix` sets the marker (`_begin_fix` saves), runs the improver, then sets
`fix`, `total_fixes`, the defects, the rung PASS and `passed_run_dirs`, and returns `advance` without saving. The
next rung archives, makes its stage folder and launches without saving. So the state is **not** saved between the
fix and the next launch. On disk in that window: the attempt says `in_progress`, the rung `pending`,
`total_fixes` 0.

Seen (scenario d, kill while `csv-report-c1` runs): the resume rolls back the finished and verified trivial fix
(pinned at `hello-interrupted-c1`), calls the improver again for the same finding, relaunches `csv-report-c1`, and
ends PASS with `total_fixes` 1. Two improver sessions for one fix. (The probe's second fix commit came out
byte-identical to the first because both were made in the same second by the same fake; that is why the first
commit reads as reachable. In a real voyage the improver's second commit differs.)

Same input on the parents: 1.1.0 rolls back the finished fix and drops it (its rung was already PASS on disk), no
second improver. The local line halts `HALT_DIRTY_WORKTREE_RESUME` on every resume. A kill only matters here
(SIGKILL, reboot, SIGHUP: there is no SIGHUP handler); Ctrl-C and SIGTERM reach `finally`, which saves.

Verdict: **handled twice**. The marker of 1.1.0 removes the local line's dead end, but the missing save remains,
so the improver runs a second time and the first, verified fix is discarded (kept only as a ref and a patch).

### e. The judge's `defer`

`triage.admitted_trivial` still admits a supported minor finding whose disposition is `defer` or `implement`;
`judge.validity` refuses `implement` for a minor finding, so `defer` is the word that starts a trivial fix.

Seen (scenario e, passing run, one supported minor finding): `defer` gives `TRIVIAL_DIRECT_FIX` with 1 trivial
item; `implement` makes the judgment invalid; `owner_review` and `investigate` give `PASS_ADVANCE`. The suite
itself relies on it: in `test_trivial_advance_and_final_rung_confirmation_smoke` the judge answers `defer` and the
test expects two trivial fixes.

Verdict: **kept** in the sense of unchanged: the 12-06 finding (R4) still stands in the merged code. It was not a
merge question.

### f. Resume after a rejected trivial fix (found while checking the table)

The merged trivial branch leaves the rung as it was when the fix is rejected; 1.1.0 had set it PASS before the
fix. On resume the attempt's `fix.status` is `rejected`, so `cycle_num = last_cycle` and the whole cycle runs again.

Seen (scenario f): merged engine: launches `hello-c1`, `hello-c1` again, `hello-confirm-c1`; reviews the same;
two attempts with cycle 1. 1.1.0: launches `hello-c1` once, resume advances. `VOYAGE.md` ("When a voyage
halts", `HALT_VERIFICATION_RED`) still describes 1.1.0's behaviour.

Verdict: **lost** (a 1.1.0 behaviour other than the three named), and the shipped table is wrong about it.

### g. A voyage started under 1.1.0, cut short in a trivial fix, resumed by 1.2.0

Seen (scenario g): `ROLLED_BACK`, then `RESUMED_PASS` (1.1.0 had already set the rung PASS), the fix is dropped,
PASS; `open_defects` and `holistic_audit` are added by `setdefault`. That is 1.1.0's outcome. **Kept**.

## 5. The two real-case checks of 12-04, repeated

Method reconstructed from the journal and the old output: the third voyage's state
(`~/e2e-runs/sail-pass-20261202-135838/voyage-state.json`, read, not written) with its last attempt (the
second checkers-c3 record, written after the halt) removed, checkers set `pending`, paths moved into a temporary
repository and campaign, fake `result.json` in the passed run folders, then `--resume` with fakes.

| | 12-04 (1.1.0 candidate), `resume-real-case-check.txt` | 2026-12-07, merged engine |
| --- | --- | --- |
| recorded c3 attempt | NON_TRIVIAL_REITERATE, valid, fix None, no `record_ids` | same |
| banners | RESUMED_PASS hello, battleship; RESUMED_TRIAGE checkers-c3 (2 findings); PLANNING_FIXING; RE_ITERATING -> 4; LAUNCHING c4; PASS_ADVANCE; PASS | identical sequence |
| launches | `['checkers-c4']` | `['checkers-c4']` |
| fix calls | checkers, cycle 3, the two findings, `record_ids` [] | same |
| checkers attempts | 1 applied, 2 applied, 3 applied, 4 PASS_ADVANCE | same |
| live dirs | battleship-c3, checkers-c3, checkers-c4, hello-c2 | battleship-c3, checkers-c4, hello-c2 (the probe made no checkers-c3 folder) |
| holistic gate | (did not exist) | `gate_pass` True |

The interrupted-fix check (`interrupted-fix-on-old-engine.txt`), repeated on the merged engine with the same
dying improver and main moved on:

| | 12-04, engine before 1.1.0 | merged engine |
| --- | --- | --- |
| after the crash | HALT_ERROR, fix None | HALT_ERROR, fix `in_progress` with `pre_fix_sha` |
| resume | PASS, launches hello-c1, hello-c1, hello-c2 | PASS, launches hello-c1, hello-c2 |
| partial improver commit reachable from the branch | True | False |
| live dirs | hello-c1, hello-c1.failed-…, hello-c2 | hello-c1, hello-c2 |

## 6. What else changes for a `--resume` on an older voyage

- State keys read: `record_ids` or else `learning_records`; `pre_fix_sha` is optional (the guard is skipped when
  it is missing); `open_defects` and `holistic_audit` are added with `setdefault`. A state written by 1.1.0 (no
  `dossier`, no `pre_fix_sha`, no `open_defects`) and the third voyage's state of 12-02 (no `record_ids`) resumed
  without an error (scenarios g and the real case). No missing key raised.
- A trivial fix cut short under 1.2.0 is re-applied; under 1.1.0 it was dropped. A trivial fix rejected under
  1.2.0 runs its whole cycle again on resume; under 1.1.0 the rung advanced.
- From the local line, newly in force for 1.1.0 users: a review that does not account for each hard-invariant and
  high dossier signal is retried and can end `HALT_ASSESSMENT_INVALID` (a resume then reruns the whole cycle);
  the confirmation smoke must triage `PASS_ADVANCE` or the voyage halts `HALT_CONFIRMATION_FAILED`; the closing
  audit can halt `HALT_HOLISTIC_FINDINGS`; a material fix that makes no commit after a resume that merged a
  `skills/shiploop/` change is recorded `resolved_by_sync` and the rung runs again; each attempt stores its whole
  dossier in `voyage-state.json`.
- `VOYAGE.md` still says the dossier is handed to the judge; `_assess_run` passes it only to the reviewer.

## Verdict

Yes, 1.2.0 can sail the next voyage: the three 1.1.0 behaviours hold, the rollback always runs before the local
line's pending-fix recovery so one interrupted fix is rolled back once and applied once, and the dirty-worktree
guard cannot block a fix that carried the marker. Two named defects can go to the building session without
blocking it: (1) no save after a trivial fix, so a SIGKILL while the next rung runs rolls back a finished fix and
runs the improver again (scenario d: trivial fix on `hello`, kill during `csv-report-c1`); (2) a rejected trivial
fix no longer advances on resume, the whole cycle runs again, and `VOYAGE.md`'s `HALT_VERIFICATION_RED` row says
the opposite (scenario f).

## Limits and what was not run

- Fakes only: no real improver, reviewer, judge, run or Hub. A real improver session cannot be killed half way here;
  the crash is a raised exception after a partial commit, and a SIGKILL is simulated by putting back the state
  file as it was before `finally` ran.
- The bypass kept in R1 (`synced_merged`) was exercised only with state files of the local line edited by hand;
  no real one exists under `~/e2e-runs`. Other campaign folders (for example under the system temp folder) were
  not searched.
- Not exercised: a second interruption of the same fix (the 12-04 entry says the ref and patch are overwritten and
  a third would fail on the stage move; the code is unchanged), a crash between the rollback and the save that
  follows the sync (the state would record `interrupted_fix` again with no ref), a voyage with hosted rungs or
  `--strict`.
- The suite's one error on the export is environmental; the suite was run in a git-initialised copy to show it.
- During cleanup of an empty probe folder of my own I used `rm -rf` on a path held in a shell variable once
  (`S/bp-probe`, inside this review's scratch folder); nothing else was removed.
