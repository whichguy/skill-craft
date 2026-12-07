# Survey report: the two unmerged lines of the Sail engine

Written on 2026-12-06 by a read-only research agent (Opus) for the review entry of that date in
`docs/sail-shiploop-journal.md`. It changed nothing and ran no model session, test tier or E2E case. The counts the
reviewing session took again itself are in `recount.txt` (script `recount.py`); every other number here is this
report's own count and is marked in the journal as "survey". Scratch paths it names no longer exist.

---

## Sail engine: reconciling line O (origin/main) with line L (local main)

Labels: READ means I read the code; RUN means I ran a read-only command and saw its output. File versions are extracted under /private/tmp/claude-501/s/574173668006/scratchpad/agentA/ (voyage-O.py, voyage-L.py, merged-voyage.py and others).

### The three things that matter most
1. **Both lines rebuilt resume (Findings 1 and 2) in ways that cannot both stay.** O writes a marker before the improver starts, then on resume pins the improver's work, rolls it back, and only after that merges repo HEAD. L writes no marker. On resume it merges repo HEAD first, then compares HEAD with `pre_fix_sha`. If the merge happened, it skips that check and runs the fix again on top of whatever the improver left. That brings Finding 2 back on L whenever main has moved. L also never got O's stop check before a fix, so Finding 6 is still open on L. (READ)
2. **L does not save state after a trivial fix, and the live voyage is in that window now.** Neither line saves after a `PASS_ADVANCE` either. On L, a hard kill now leaves the voyage stuck at `HALT_DIRTY_WORKTREE_RESUME`. Merging O into main while this voyage is down turns that into a second improver run on top of 00b389348. Details in Q3. (READ, and RUN on the live state)
3. **Neither line gives Finding 3 a symptom check.** L's "verified" means the next run of the same case drew no admitted material finding. L also adds two new halts that depend on chance or on the reviewer model, and one of them, the holistic gate, has no way forward on resume. (READ)

### Q1. Behaviour table

| | O (origin/main) | L (local main) | Relation |
|---|---|---|---|
| a. Resume a judged cycle whose fix never started | Present: `resumed_attempt` in `run_voyage`, banner `RESUMED_TRIAGE`, attempt key `record_ids`. Only for `NON_TRIVIAL_REITERATE`; an unstarted trivial fix is dropped (rung already PASS). | Present: resume branch calls `_apply_pending_fix` (needs `args.resume`). Covers both `NON_TRIVIAL_REITERATE` and `TRIVIAL_DIRECT_FIX`. Key `learning_records`, no banner. | Same idea; they conflict on trivial handling, key name and banner |
| b. Fix marker and `--resume` | `_begin_fix` saves `fix={status:in_progress, mode, pre_fix_sha}` before the improver. `_roll_back_interrupted_fix` (runs after `recover_withheld`, before `sync_worktree_from_ref`) pins at `refs/shiploop-sail/<id>/<case>-interrupted-c<n>`, keeps the patch and stage under `stages/<case>-c<n>/interrupted-fix/`, `reset --hard` plus `clean`, then clears `fix`. | No marker; `fix` stays null while the improver runs. `pre_fix_sha` is saved in the attempt. Resume merges first; then if HEAD ≠ `pre_fix_sha` and no merge happened → `HALT_DIRTY_WORKTREE_RESUME` (no pin, no reset). If a merge happened, the check is skipped and `pre_fix_sha` is overwritten. | Conflict |
| c. SIGINT/SIGTERM | `_on_signal` sets `stop_event` and forwards only to `run.py`. Review, judge and improver sessions run to the end. `_begin_fix` halts `HALT_INTERRUPTED` before the improver starts. | Same handler, but no check before a fix, so an improver starts after a Ctrl-C during review. | O covers more |
| d. What ends as PASS | All rungs PASS and not dirty. The confirmation smoke needs only run pass and wiring; its review is recorded but does not gate. | Same, plus: the smoke must triage `PASS_ADVANCE` (else `HALT_CONFIRMATION_FAILED`), and `holistic.build_holistic_audit` must return `gate_pass` (else `HALT_HOLISTIC_FINDINGS`). | Complementary; L adds chance |
| e. Dossier | Absent | Deterministic `dossier.build_dossier`, reading `metrics.json`, `result.json`, `events.jsonl`, `work/` (git status, ls-files, script tags) and the engine `trace.jsonl`. Writes `anomaly-dossier.{json,md}` into `live/<case>-c<n>/`. The whole dossier is also stored in the state attempt. Used in: the reviewer prompt (`review._dossier_prompt_block`, which demands `signal_accounting`), validity (`triage.signal_accounting_valid` before the judge and in `_review_and_judge_valid`), and the holistic audit. The judge is not passed it. | L only |
| f. Ledger after a fix | Applied fix: no event (`fixer.apply_fix_cycle`, except `--strict`). Rejected fix: `rejected_at_purpose` via `_reject_and_rollback`. | Same ledger behaviour. Adds `state["open_defects"]` in the state file only (open → fixed / resolved_by_sync → verified), keyed by reviewer discovery id. | Gap open on both |
| g. Delivery | Unchanged: `--autopilot` defaults to True, and `_restore_main` can still run `reset --hard` on the canonical checkout | Same. The live voyage runs `--worktree-only` (RUN, from `ps`) | Same |
| h. Rejected fix on a passing rung | Halts `HALT_VERIFICATION_RED`. The rung is set PASS before a trivial fix, so resume advances. | Halts. The rung is set PASS only after success, so resume runs the whole passing cycle again. | L regresses the base behaviour |

### Q2. Conflicts

RUN: `merge-tree` gives tree 449dedc2…, with conflicts in 2 files and 5 regions.

| File and region | O wants | L wants | Recommendation |
|---|---|---|---|
| `VOYAGE.md`, `--resume` bullet | Order as the code does it: restore, roll back, merge | "sync … first, restore withheld" (the old wrong order; L's own code restores first), plus a dossier/holistic bullet | O's text, adjusted to the agreed resume design, plus L's dossier bullet |
| `voyage.py` R1, setup before the rung loop | `resumed_attempt` and the `record_ids` cycle rule | Pending branch: `_apply_pending_fix`, the dirty-HEAD halt, `resolved_by_sync` | Combine: O's marker and rollback for in-progress fixes; L's `_apply_pending_fix` for `fix: null`; drop the "merge happened" bypass; one key name; the trivial case is an owner decision |
| R2, cycle body | Call `_run_and_assess_cycle` | Inline body with dossier, `open_defects`, `pre_fix_sha` | O's helper with L's additions moved into it; otherwise O's helper (it merges in clean) is dead code without the dossier |
| R3, trivial branch | Inline, rung PASS before the fix, `_begin_fix` | `_apply_pending_fix` | L's helper as the single fix path, with O's `_begin_fix` (stop check and marker) inside it and the rung set PASS before the trivial fix |
| R4, material branch | Inline with `_begin_fix` | Nothing (handled in the helper) | As R3 |

**Merges clean but wrong together:**
- The resume setup merges clean with both O's rollback loop and L's `resumed_sync_res`.
- `_begin_fix` merges in but nothing calls it from L's module-level helper (it needs `stop_event` and `state` passed in).
- The attempt id key is split: `record_ids` (O) and `learning_records` (L).
- O's "When a voyage halts" table goes into L's engine. It says an unstarted trivial fix is dropped, gives an O-meaning for `HALT_CONFIRMATION_FAILED`, and omits `HALT_HOLISTIC_FINDINGS` and `HALT_DIRTY_WORKTREE_RESUME`.
- In `SKILL.md`, O's resume row (roll back) sits next to L's text (apply the pending fix). Version 1.1.0 plus L's pending minor note gives 1.2.0, which is fine.
- No duplicate test names (RUN): the merge has 29 distinct tests.

### Q3. Defects in L
1. **State save gap (READ, matches the live state, RUN).** After the attempt is saved (`report.write_voyage_artifacts` after `attempts.append`), the trivial branch of `_apply_pending_fix` runs, in order: `fix_fn` (improver and verification), `attempt_rec["fix"]=…`, `total_fixes+=1`, `_mark_case_defects`, rung PASS, `passed_run_dirs`, return. None of these saves. The next rung then archives, makes its stage folder, emits LAUNCHING and runs `_execute_rung_run`, also without saving. The next save is after battleship's assessment, or in `finally`. `finally` covers exceptions and SIGINT/SIGTERM, but not SIGKILL, a reboot, or SIGHUP (no handler, so closing the terminal is enough).
   - **If killed now:** sync finds a788ff7fe already an ancestor (up to date). Hello is pending with `fix: null`, triage TRIVIAL, and `pre_fix_sha` 501efcdd8 ≠ HEAD 00b389348, so it halts `HALT_DIRTY_WORKTREE_RESUME`. Every later resume halts the same way.
   - **If main moves first:** the check is skipped and a new improver repeats the fix on top of 00b389348. Hello is not run again and the fix commit is kept but unrecorded; `total_fixes` comes out one short.
   - The halt is deliberate (Case C of L's resume test); the missing save is the defect.
   - The same gap after `PASS_ADVANCE` exists on both lines: a finished passing cycle is run again. On O, the same window rolls back a finished, checked trivial fix (it is pinned, not lost).
2. **The merge bypass keeps unchecked partial improver commits** (READ).
3. **Holistic dead end** (READ). The gate halts on any hard-invariant signal in the final attempt of a PASS rung, even one the reviewer routed to the harness. Resume reuses the same files and halts the same way.
4. **PASS depends on chance** (READ). The smoke must draw zero admitted findings; a minor one gives TRIVIAL, not `PASS_ADVANCE`, and resume draws again. `resolved_by_sync` credits any `skills/shiploop/` change on main to the finding.
5. **A new halt that depends on the reviewer model** (READ): three reviews that fail `signal_accounting` → `HALT_ASSESSMENT_INVALID`, and resume then runs the whole cycle again, run included.

### Q4. Dossier and holistic audit
Both are deterministic Python and need no model session. The dossier runs after each run, before review. The holistic audit runs once, when every rung has passed.
- **The dossier** fails a voyage only through the reviewer: the reviewer session (role "reviewer", default model, up to 3 tries, `review()` timeout 1200 s) must account for every hard-invariant and high signal.
- **The holistic audit** fails a voyage directly. Its open-defect half is nearly unreachable, because every way a rung reaches PASS also marks that case's defects verified. Its `escalated_recurring` list is report-only.
- **Finding 3** stays open on both lines: nothing links a finding to a signal across cycles.

### Q5. Tests
RUN: base 21, O 25, L 25.
- **O's tests that L's engine breaks (READ):**
  - `test_resume_applies_recorded_nontrivial_triage_without_rerunning_cycle`: no banner, wrong key.
  - `test_resume_rolls_back_interrupted_fix_before_sync_and_reapplies_it`: no marker; L would give `HALT_SYNC_CONFLICT` on the uncommitted edit.
  - `test_signal_during_assessment_halts_before_starting_fix`.
- **L's tests that O's engine breaks:**
  - All four new ones. Among them, Case D of `test_resume_pending_fix_recovery_sync_resolution_and_dirty_halt` re-applies a trivial fix, which O drops by design.
  - `test_confirmation_smoke_triage_failure_and_holistic_scorecard_and_seal` requires the smoke to gate.

### Other things I found
- a788ff7fe fixes by hand the two dropped checkers-c3 findings (`D-MUTATION-MUTATES-E2E-SCRIPT`, `D-ENTRY-START-NESTED-MARKDOWN`). That supersedes O's journal line "Both defects are still in ShipLoop". Their ledger records still read `admitted`.
- L has no `docs/sail-shiploop-journal.md`.
- L's `VOYAGE.md` says the dossier is handed to the judge; the code does not pass it.
- L stores each full dossier inside `voyage-state.json` (25 KB after one attempt).
