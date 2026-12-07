# Sail the ShipLoop: journal

For the next session that changes `skills/sail-shiploop/` or `test/shiploop_e2e/sail_lib/`, and for the owner
deciding the open items at the end. Newest entry last. A claim that later proves wrong is marked superseded with
the date and the reason, not deleted.

Terms used here. A **voyage** is one `sail.py` campaign: an ordered list of E2E cases (**rungs**) run one after
another. A **cycle** is one run of a rung's case plus its review, judgment and triage; a rung is run again
(cycle 2, 3, ...) after a fix. A **finding** is something the reviewer session reports about ShipLoop; it is
**admitted** when the judge session supports it and it is in scope to fix. The **ledger** is
`test/shiploop_e2e/learning-records.jsonl`, one record per finding.

## 2026-12-04: review of the engine against its three real voyages

**Question.** Where does the engine lose finished work, lose time, or change ShipLoop without evidence?

**Method.** Read the skill card, `VOYAGE.md`, every module of `test/shiploop_e2e/sail_lib/` and its hermetic suite
`test/shiploop-e2e-sail.test.py`, and the commit messages that built them
(`1fc1bbb3213f2fc593f70b3044a8409224ffe658`, `be2acf5e1e455218bfa70242bd027fff7533a401`,
`9034129b2f97d18e1f4eba5d6a828088e0f1a4b6`, `6babdab5fa734b303903cb627a75694bc0354d90`,
`4eb571b2e652df1ecf17607420e66e8277ebb066`). Then read the state files of the three voyages run so far, all on
2026-12-02 with the default profile (subject, reviewer, judge and improver all Antigravity Orchestrator Neon).
Their raw folders are outside the repository (`~/e2e-runs/sail-pass-20261202-*`); the compact export is
`docs/sail-shiploop-evidence/voyages-2026-12-02.json`. No model session was run for this review.

**The three voyages** (times UTC, from `voyage-state.json`):

| Voyage | Ran | Ended as | What happened |
| --- | --- | --- | --- |
| `sail-pass-20261202-073713` | 15:37 to 17:00 (84 min) | `HALT_VERIFICATION_RED` on rung 1 | `hello` passed; two findings admitted; the improver's fix was rejected because one of its tool calls named a held-out file. `battleship` and `checkers` never ran. Cause removed afterwards by `0eba4efa6822de9533f39d0855b32703f2986d5f`. |
| `sail-pass-20261202-115552` | 19:55 to 21:24 (89 min) | `HALT_VERIFICATION_RED` on rung 1 | `hello` passed; one minor finding went to the trivial-fix path; the improver hit its 2,700 s limit with five files uncommitted, so the fix was rejected. `battleship` and `checkers` never ran. Its instructions were narrowed afterwards by `fa7d80bd1972bfa9a7a49708757f937b467b958b`. |
| `sail-pass-20261202-135838` | 21:58 on 12-02 to 04:59 on 12-04 (about 10.5 h of work, with a 20 h pause at a halt) | `PASS`, run with `--worktree-only` | Nine graded runs, five fixes applied, one halt at the old cap of 3 cycles, one resume. Detail below. |

Cycle by cycle in the third voyage (every run passed its graded checks):

| Rung | Cycle | Admitted material findings | Then |
| --- | --- | --- | --- |
| hello | 1 | 1 | fix `658b5b237e5c37904f5cdc01b898dc1e3e13ac87` |
| hello | 2 | 0 | advance |
| battleship | 1 | 2 | fix `7e98329a748dc2857bd34a53e586e3be3952a92f` |
| battleship | 2 | 2 | fix `12da98278d44f24f54a6985c5d1fdf09b0180d77` |
| battleship | 3 | 0 | advance |
| checkers | 1 | 2 | fix `bd12ebe025bbf13f72d4f5ce7feb5cedec272be1` |
| checkers | 2 | 2 | fix `ec2288f8f78569854a4764c135267087dd4f7492` |
| checkers | 3 (first run) | 2 | halt `HALT_MAX_CYCLES`; no fix |
| checkers | 3 (run again on resume) | 0 | advance |

### Finding 1 (firm): resume threw away a finished cycle and its admitted findings

The first `checkers` cycle 3 passed and admitted two findings (`D-MUTATION-MUTATES-E2E-SCRIPT`,
`D-ENTRY-START-NESTED-MARKDOWN`). The voyage halted at the cap, and the owner raised the cap so that those two
would be fixed (the message of `6babdab5fa734b303903cb627a75694bc0354d90` says so). On `--resume`, `run_voyage`
kept the cycle number (no fix had been applied), found `live/checkers-c3` on disk, moved it aside as
`checkers-c3.failed-20261204-041739` and ran the whole cycle again. That run's review admitted nothing, the rung
advanced, and the two findings were never fixed. The state file holds two `cycle: 3` records for `checkers`; the
ledger still has both records (`LR-20261203-fffe3d`, `LR-20261203-a61c17`) at `admitted`.

Cause: the attempt record kept the triage but resume never read it, and it did not keep the ledger record ids
the fix step needs.

### Finding 2 (firm, reproduced on the unchanged engine): a fix cut short leaves unchecked improver work on the branch

Nothing records that a fix is under way or which commit it started from. If the process dies or raises while
the improver runs (a session of up to 45 minutes), its commits and edits stay on `sail/<id>`. Resume then runs
the cycle on top of work that never went through the scope, boundary, change-note or verification checks, and a
later delivery would carry it. No real voyage hit this. Reproduced with mocked sessions on the engine at
`822032a1b7720c6e9130275097f49109710c226e`: after a fix that committed and then raised, the state showed no fix,
resume ran the cycle again, the improver's commit was still reachable from the branch head, and the voyage ended
`PASS` (`docs/sail-shiploop-evidence/interrupted-fix-on-old-engine.txt`).

### Finding 3 (firm, measured): a voyage ends when one run of each case draws no admitted finding

In the third voyage all nine runs passed, and six of the nine assessments still admitted material findings
(11 findings). The five fixes changed 12 files under `skills/shiploop/` (327 lines added, 51 removed) with
1,152 lines of tests, and shipped as ShipLoop 2.27.4 (`822032a1b7720c6e9130275097f49109710c226e`). No fix was
started by a failing check, so the run passing again afterwards says nothing about the fix. The same ShipLoop
code drew two admitted findings on one `checkers` run and none on the next. So how long a voyage runs, and what
it changes in ShipLoop, depends on which run happens to draw no finding.

Measured afterwards on the saved runs (one read-only pass, four claims recounted; full table, commands and
limits in `docs/sail-shiploop-evidence/fix-effect-2026-12-04.md`): for each fixed finding, the symptom its
evidence cited was counted in the run before the fix and in the next run of the same case. Ten symptoms (one
finding cited two):

| Result | Count | Which |
| --- | --- | --- |
| gone | 5 | suite refusal (1 to 0); `complete` chained after other commands (11 to 0 of 37); mutants drawn from manifests and inline styles (3 of 16 to 0 of 16); `rm` of loop state files (22 to 0); a test-named file outside `test/` (1 to 0, both later runs) |
| came back | 2 | a hand-written `-done.json` (once in each run, just after a compaction, despite the new "never write or edit that file" text); a browser test picked up by bare `node --test` (again in the next run under another path, refused there by a check ShipLoop already had) |
| cannot tell | 3 | the later run never reached the situation: fixed-port probe, wrapped-result refusal, inner host-dependent drift |

What this does and does not show:

- Each row is one run before and one run after. The `rm` behaviour occurred in one of the six runs made on code
  without its fix (0 in the other five), so 22 to 0 cannot be told from chance.
- Six of the nine fixes are guidance text only, two change code, one both. Both that came back are text only,
  and both recurrences sit just after a compaction.
- Two text fixes moved the problem instead of removing it. The card text of
  `bd12ebe025bbf13f72d4f5ce7feb5cedec272be1` covered `test/` only, and the next run put its browser test under
  `scripts/` with a test name. The text of `ec2288f8f78569854a4764c135267087dd4f7492` names
  `scripts/browser-e2e.mjs`; the next run used that exact name, and that produced one of the two cycle-3 findings.
- The cycle-3 re-run was clean because neither situation arose again (it happened to name its script
  `browser-verify.js`, which an existing pattern excludes), not because anything was fixed. Both defects are
  still in ShipLoop.
- Status: interim. The code fixes that were reached worked (1 of 1); the text fixes are 4 gone, 2 back, on single
  runs. Nothing here says the loop does harm; it says the loop cannot tell which of its fixes worked.

The ledger cannot tell a fixed finding from an open one: the engine appends no event after a fix, so the eight
records whose fixes shipped are at `admitted`, the same as the two that were dropped, and
`learning_records.reviewer_view` lists all ten to the next reviewer as live. That view is also at its
6,000-character limit (6,039 characters on 2026-12-04), so it will start leaving records out as voyages add them.

### Finding 4 (firm): two of three voyages ended on rung 1 over the improver's procedure, with the rung passing

See the table above: 84 and 89 minutes, `battleship` and `checkers` not reached. Halting on a rejected fix is the
documented design (`VOYAGE.md`, step 4). After such a halt `--resume` already moves on (a passing rung whose
trivial fix was rejected is at PASS; a rejected non-trivial fix runs the same cycle again), so the halt is a
pause for the operator, not a dead end. Whether the engine should roll back, record and keep sailing by itself
is an open decision.

### Finding 5 (by reading; never run): autopilot delivery

No voyage has run delivery (`delivery` is null in all three states; the third ran `--worktree-only` and the
release commit was cut outside the engine). Two things stand out in `deliver_voyage`:

- It is on by default. A voyage that passes merges model-written ShipLoop changes to `main`, cuts a release,
  pushes and refreshes every host, with no person looking at the diff.
- After fast-forwarding the canonical checkout's `main` it runs `release.py` there, and on failure
  `_restore_main` runs `git reset --hard` on that checkout. The checkout was last checked clean several minutes
  earlier (a quick-tier run sits in between). Another session's edit or commit made there in that window would
  be wiped or dropped. Cutting the release in the voyage's own worktree first, and only then fast-forwarding
  `main`, needs no reset at all. `release.py` has no check on the branch name; that it runs correctly from a
  linked worktree is not verified.

### Finding 6 (by reading): Ctrl-C during review, judgment or a fix waits for that session to finish

`run_voyage` replaces the SIGINT and SIGTERM handlers with one that sets a flag and forwards the signal to the
rung's `run.py` only. Review, judge and improver sessions are started by `hosts.run_agent` in their own session
(`start_new_session=True`), so the terminal's signal does not reach them and the engine waits, up to 2,700 s
for an improver. A signal that arrives during review is not acted on before the fix either: the engine goes on
to start an improver session. Stopping a session already running needs a change in `hosts.run_agent`, which the
whole harness shares. A hard kill of `sail.py` leaves such a session without a parent; whether it then keeps
running was not tested.

### Observation: one model in all four roles

`hosts.ROLE_DEFAULTS` gives subject, reviewer, judge and improver the same model (owner's choice of
2026-11-25). The review and judgment are separate sessions, but they share the subject's blind spots, and the
fixes of the third voyage were all prompted by one host's behaviour. Not tested here.

## 2026-12-04: resume continues from the record (Findings 1 and 2, and the start-after-signal part of 6)

The change, in the commit that adds this entry:

- `run_voyage` keeps the ledger record ids in each attempt record (`record_ids`). On `--resume`, a cycle that
  was run and judged but whose material fix never started goes straight to that fix from its recorded findings
  (banner `RESUMED_TRIAGE`); it is not run again and no second attempt record is written.
- A fix is marked in the state file before the improver starts (`fix.status` is `in_progress`, with the commit
  it started from). On `--resume`, `_roll_back_interrupted_fix` pins whatever the improver left at
  `refs/shiploop-sail/<campaign>/<case>-interrupted-c<n>`, keeps its patch and its stage folder under
  `stages/<case>-c<n>/interrupted-fix/`, resets the worktree to the starting commit, and only then merges repo
  `HEAD`. A material fix is then applied again; an unfinished trivial fix is dropped, its rung being at PASS.
- A signal that arrives during review or judgment halts the voyage before a fix starts.
- `VOYAGE.md` has a new section, "When a voyage halts": what each status means and what `--resume` does next.

Checks, all on the changed tree:

- Four new tests in `test/shiploop-e2e-sail.test.py`, each seen failing on the unchanged engine first
  (`docs/sail-shiploop-evidence/resume-red-before-fix.txt`), then the suite at 25 of 25.
- Moving the rollback after the merge makes the second test fail (`HALT_SYNC_CONFLICT`), so the test holds the
  order.
- The quick tier pinned to the base commit: 63 suites, pass.
- The real case: a copy of the third voyage's state, cut back to its halt and resumed with mocked sessions, sent
  the two recorded findings to the fix step and launched only `checkers-c4`
  (`docs/sail-shiploop-evidence/resume-real-case-check.txt`).
- Not run: a live voyage.

Known and left as they are:

- A state file written before this change has no `record_ids`, so a resumed fix on it gets none: a rejected fix
  then does not mark the ledger records, and `--strict` opens a new record.
- Running the same cycle again after `HALT_VERIFICATION_RED` or `HALT_NO_COMMIT` reuses the fix's stage folder,
  so the earlier `fix-plan.md` is still there and would satisfy the plan check.
- A second interruption of the same cycle's fix overwrites the `-interrupted-c<n>` ref and patch; a third would
  fail on moving the stage folder.
- After `HALT_ASSESSMENT_INVALID`, or a stop during review, resume still runs the whole cycle again although
  only the review needs repeating. No real voyage has hit this.

## Open decisions (owner), as of 2026-12-04

1. **What counts as progress for a fix on a passing rung.** Options: (a) keep as is; (b) keep fixing, but the
   next cycle must show the symptom the finding cited is gone, and the ledger record is closed with that
   result; (c) on a passing rung only record the finding, and fix only when a rung fails.
2. **Delivery.** Make `--autopilot` opt-in (default `--worktree-only`), and cut the release in the voyage's
   worktree so the canonical checkout is only ever fast-forwarded.
3. **A rejected fix on a passing rung.** Halt (today), or roll back, record and sail on, halting only when a
   held-out file may have been exposed or the grading changed.
4. **Stopping a running session on Ctrl-C** (`hosts.run_agent`).
