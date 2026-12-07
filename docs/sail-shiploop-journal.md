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
  still in ShipLoop. (Superseded 2026-12-06 for the canonical checkout's local `main` only:
  `a788ff7fe0d56066e793529cc34ef15fac027024`, a commit of another host's session that is not pushed, changes
  the mutation scope and the entry opener for both situations and cites the `checkers-c3` run. On `origin/main`
  the sentence still holds, and both ledger records still read `admitted`.)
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

Carried forward on 2026-12-06: none of the four was answered, and they are decisions D2, D3 and D6 of the entry
below, which also says what the review of that date recommends for each.

1. **What counts as progress for a fix on a passing rung.** Options: (a) keep as is; (b) keep fixing, but the
   next cycle must show the symptom the finding cited is gone, and the ledger record is closed with that
   result; (c) on a passing rung only record the finding, and fix only when a rung fails.
2. **Delivery.** Make `--autopilot` opt-in (default `--worktree-only`), and cut the release in the voyage's
   worktree so the canonical checkout is only ever fast-forwarded.
3. **A rejected fix on a passing rung.** Halt (today), or roll back, record and sail on, halting only when a
   held-out file may have been exposed or the grading changed.
4. **Stopping a running session on Ctrl-C** (`hosts.run_agent`).

## 2026-12-06: review of ShipLoop and of Sail, and an improvement plan

**Asked (owner, 2026-12-06).** A review of ShipLoop and of its end-to-end testing (Sail), and a plan for the key
improvements.

**Method.** No model session, test tier or E2E case was run, and nothing but this journal and its evidence folder
was changed. Three read-only research agents surveyed (a) the two unmerged lines of the engine (Opus), (b) where
ShipLoop grew since 2.3.0 and what the run record shows (Opus), (c) the records of the four voyages, one of them
running during the review (Sonnet). Their reports are kept whole in `docs/sail-shiploop-evidence/review-2026-12-06/`
(`engine-lines-compared.md`, `shiploop-growth-and-trends.md`, `voyage-census.md`). Below, **recount** marks a
number the reviewing session took again itself (`recount.py`, output `recount.txt`, same folder), **read** marks
code it read itself, and **survey** marks a number that is a report's own.

**Terms added here.** **Line O** is `origin/main` at `87cf3e399439f4b5e2d689e7bc52c59979c9f9f0` (sail-shiploop
1.1.0, the entry above). **Line L** is the canonical checkout's local `main` at
`a788ff7fe0d56066e793529cc34ef15fac027024`: three commits of an Antigravity session, not pushed
(`ba3a9ba958e31e073e0b1fa32c92ba21a033559b` harness telemetry, `37dba083aa9a5ec9f04da32ce5cce78a309083f8` the
dossier, a second resume recovery and a closing audit, and `a788ff7fe…` a ShipLoop fix). Both start from
`822032a1b7720c6e9130275097f49109710c226e`. A **signal** is a count the dossier (`sail_lib/dossier.py`, line L
only) takes from a run's records by script, for example the number of terminal outputs the host cut short. A
**packet** is the text ShipLoop's script hands the model for one stage. A **driver** is the host and model that
runs ShipLoop in a test.

### State at 22:30 PST

1. **Two lines of the engine, unmerged for two days.** The canonical checkout is 3 commits ahead of and 3 behind
   `origin/main`. A trial merge (`git merge-tree`, nothing written) conflicts in `sail_lib/voyage.py` (four
   regions) and `VOYAGE.md` (one), and merges cleanly but wrongly in several more places (survey, Q2).
2. **A voyage is running on line L.** `sail-first2-20261206-2110`, started 21:10 by the Antigravity app with
   `--cases hello,battleship --source checkout --worktree-only`. It is another session's run and was only read.
3. **CI on `main` has failed since 2026-11-30.** All seven runs after the last green one
   (`2e0807eeb`, 11-30 02:48 UTC) failed. The newest fails on one test, `shiploop-head-order`
   (`test_packet_one_places_progress_view_inside_head_window_without_duplicating_chrome`), added by
   `4bc48df9414a151741b48087b752b9f91a521bdb`: it sets `SHIPLOOP_VIEWER_URL` to `http://bigdog:41730`, and
   `shiploop_registry.external_viewer_url` accepts a host name only if it is this machine's (read). Four release
   commits were pushed while it was red (`fd3341eff3a95d867ae64fff9ef85d06e8c5fb00`,
   `2ac5c8b5c2e0e1a6cb27046c5431f68b989eaf23`, `822032a1b…`, `87cf3e399…`); the last of the four was this
   journal's own session. The earlier six failed runs were not read.
4. **Servers left running with no parent process** (`ps`, 22:25): 60 `node src/server.js` processes started
   11-30 in `brownfield-tickets-*` temp folders (the ticket fixtures), and 17 `shiploop_progress --serve` Hub
   servers started 11-24, 11-30 and 12-02, three of them the Hubs of the three finished voyages. Two more Hubs
   started today belong to the running voyage. Nothing was stopped.

### Findings

**R1 (firm, recount and survey): ShipLoop has grown fast, and the record does not show it getting better.**

- Size. `skills/shiploop` went from 42,547 to 57,328 Python lines between 2.3.0
  (`fcd933c2f4ba349bc857195e10c9f4c046e03703`, 11-19) and `origin/main` (12-04), through 24 minor versions and
  about 60 release commits. By the survey's grouping the largest share is the Hub, progress and trace viewer (net
  +7,313 lines in 13 files); checks, packet text, the knowledge home and the test loop add about 7,500 more, some
  4,100 of them moved out of the navigator by `6ad7c9dd4fa1af65209eb8ff5383bd05c3d45dcf`. Of 131 commits that
  are not releases, 60 are new features and 26 are fixes prompted by an E2E or live run (survey).
- What the model is handed. On `hello`, the packet files of one run hold 479,703 characters on 10-25, 539,961 on
  11-18 and 579,531 tonight (survey for the first two, recount for the third: 31 packets). Since 11-18 the first
  packet of `spec` grew 45%, of `plan` 38%, of `test` 35% (survey). Since the 8 KB envelope
  (`f99d80939fb34c58cc15d3ddff69e607e8dbe498`, 11-30) only 86,179 of those characters are printed to the model
  and the rest sits in files it is told to open; how much it opens is not measured. The committed size tables
  (`head_table.json`, `packet_head_table.json`) were last measured on 11-12 (survey).
- Time, same case and same model (recount). `hello` on Claude Sonnet: 20 runs, all passing, median 9.2 minutes
  and 150 turns in the earlier half, 14.2 minutes and 214 turns in the later half (ShipLoop 0.58.0 to 1.29.0,
  10-09 to 11-01). `hello` on Codex Terra: 30 runs, 9.9 to 11.8 minutes. `battleship` on Sonnet: 6 runs, 13.2 to
  32.7 minutes. On Antigravity the five `hello` runs of the voyages take 20.7 to 28.2 minutes and 164 to 201
  turns, and every graded check passes in all 12 voyage runs (2 of 2 on `hello`, 4 of 4 on the games).
- The checks are full on these cases, so a pass cannot tell one version from the next. What does move (minutes,
  turns, packet size) moved up or stayed flat.
- The record stops. `test/shiploop_e2e/baselines.jsonl` has four rows for any 2.x version, all Antigravity on
  11-30, and none on Sonnet or Sol. The 12 voyage rows are only in the voyage folders outside the repository.
- Limits: hosts, models and efforts changed between groups; the Sonnet and Terra groups end on 11-01 and 11-04;
  nothing here measures the quality of what was built.

**R2 (firm, recount): the smallest case pays for the whole process.** Tonight's `hello` run (a request for a
one-file script) went through 23 stages in 20.5 minutes and 178 turns. `implement` took 0.7 minutes, 3% of the
time. No stage takes more than 10%: the cost is the number of stages, each about a minute and about ten turns.

**R3 (firm): the loop still changes ShipLoop without a check that the change worked. Tonight adds a case.**
Finding 3 above stands on both lines: nothing links a finding to a count that is taken again after its fix
(survey, Q4). In voyage 3 the five fixes left minutes, turns and cut terminal outputs where they were
(recount: `hello` 23.2 then 22.7 minutes; cut outputs 25 to 41 per run before and after). Tonight, on `hello`
cycle 1 (recount):

- The dossier raised one signal it required an account of: 25 terminal outputs cut short by the host. The
  reviewer made it a material finding; the judge disputed it and sent it to the owner, saying the fix belongs in
  the Until Loop skill, outside `skills/shiploop/`. Nothing was changed for it.
- The judge marked a second finding supported, minor, disposition `defer` (one `check` refusal in the run, which
  the run recovered from). Triage made it `TRIVIAL_DIRECT_FIX`, and the improver changed five files, 112 lines
  added, among them `shiploop_navigator.py` and `shiploop_handoff_gates.py`
  (`00b38934879b1311f95ecd444e15d8f859ec76a9` on the voyage branch). It was checked by the quick tier (35
  suites) and the offline stage suite, and the voyage went on to `battleship`. No run of any case has exercised
  the change, and its own commit message says its effect will be seen only in a later round.

**R4 (firm, read): in triage a judge's `defer` is a go-ahead.** `triage.admitted_trivial` admits a minor finding
whose assessment is `supported` with disposition `defer` or `implement`; its comment says `judge.validity`
refuses `implement` for a minor finding, so `defer` is the only word a judge can use. The judge's instruction
(`judge.py`) lists `defer` beside `implement`, `owner_review` and `investigate` as four outcomes and does not say
what `defer` means; read plainly it means not now. So the trivial-fix path runs when the judge's word says to
put the finding off. Both times that path has run it cost more than it showed: in
voyage 2 the improver hit its 45-minute limit and the voyage halted on rung 1; tonight it is the change in R3.

**R5 (firm, read and seen live): state is not saved where finished work exists.** On line L,
`_apply_pending_fix` runs the improver and the verification, records the fix in memory, marks the rung passed and
returns; the next rung is launched; the state file is written again only after that rung's assessment. Tonight
the file still said `fix: null`, `total_fixes: 0`, both rungs `pending`, `updated_at 05:59:16Z`, for more than
twenty minutes after the fix commit of 06:06:44Z, with `battleship` running since 06:14 (recount); the summary
page and the log said the same. The engine handles SIGINT and SIGTERM only (read), so a hard kill, a reboot or a
closed window (SIGHUP) in that span leaves a state that `--resume` refuses for good with
`HALT_DIRTY_WORKTREE_RESUME`. If `main` has moved by then, the check is skipped instead
(`synced_merged` in `run_voyage`, read) and resume starts a second improver on top of the unrecorded fix. On both
lines a passing cycle that advanced is not saved before the next launch either, so resume runs it again.

**R6 (firm, survey with two points read): the two lines rebuilt resume in ways that cannot both stay.** Line O
writes a marker before the improver starts, and on resume pins and rolls back whatever an interrupted improver
left before it merges repo `HEAD`. Line L writes no marker, merges first, and then either halts or, when the
merge brought anything in, runs the fix again on top of what is there, which brings Finding 2 back. Line L has
no stop check before a fix (Finding 6). Line O has no dossier. Line L sets a rung to PASS only after its trivial
fix succeeds, so a rejected trivial fix makes resume run the passing cycle again. Line L adds two halts with
weak exits: the closing audit halts on a hard signal in a passing rung and resume reaches the same halt again,
and the confirmation run must draw no admitted finding at all. The table of every behaviour and a resolution
for each conflict region is in `engine-lines-compared.md`. Each line's four new tests fail on the other line's
engine; the merged file has 29 distinct tests.

**R7 (firm, survey from file times): a cycle spends more time assessing than running, and the assessor is the
model that was assessed.** Tonight's `hello` cycle took 63.9 minutes: the run 20.8, a first review that returned
no JSON 10.3, the second review 10.3, the judge 7.3, the improver 7.6, verification 7.4. The improver's prompt
was 210,942 bytes. Subject, reviewer, judge and improver are all Antigravity Orchestrator Neon
(`hosts.ROLE_DEFAULTS`, set by `fc8dd4d26879aa5f70973bc5e61b1731746550aa` and
`e49e04bc1f2b2fcacd82fd9e596c84c294572243` on 11-25). The findings are that host's behaviours: the signal that
leads every run is its cut of terminal output at about 10,240 characters, 25 to 41 times a run. Whether any of
it holds on Sonnet or Sol is not measured, and those are the two drivers the owner said to optimise for
(2026-11-22).

**R8 (survey): the records the loop writes are not read back.** The ledger has no event for "fix shipped" or
"gone in a later run": the six records the December fixes name are still `admitted`, 13 records are `admitted`
in all, and `reviewer_view` is over its 6,000-character limit and has begun to leave lines out.
`test/shiploop_e2e/LEARNINGS.md` is 11,167 lines and 1.4 MB; four writers append to it, the release preflight
reads only its last commit date, and no code hands it to a model. Eight of the 19 fixes that followed a failing
test restored the exact wording of a prompt sentence that a test pins.

### Plan

Each step names the finding it answers and the check that shows it done. Steps 0 and 1 need only a go-ahead;
the others wait on the decisions listed after the plan.

**Step 0. While the voyage runs, leave local `main` and the voyage's worktree alone** (R5). No commit, merge or
fast-forward on the canonical checkout until it ends. If its process dies, do not `--resume` before reading R5.

**Step 1. One line of history, and CI green** (state 1 and 3, R5, R6).

- 1a. `shiploop-head-order`: give the test an address every machine accepts (`localhost`). Check: CI on `main`
  is green.
- 1b. Merge line L into a worktree cut from `origin/main`, resolved as the table in `engine-lines-compared.md`
  says: one fix path (line L's `_apply_pending_fix`) with line O's `_begin_fix` marker and stop check inside it;
  line O's `_roll_back_interrupted_fix` before the merge of repo `HEAD`; line L's branch that skips the
  `pre_fix_sha` check after a merge removed; one name for the ledger ids in an attempt; line L's dossier and
  telemetry fixes whole. Check: the tests of both lines pass, each rewritten test named in the commit with the
  behaviour it gave up; the quick tier.
- 1c. Write the state file after each finished unit: a verified fix, an advance, a rung's launch. Check: a new
  test that stops the engine between a fix and the next launch, then resumes: the passed cycle is not run again
  and the fix is neither repeated nor lost.
- 1d. The closing audit's halt gets a way forward, and "When a voyage halts" lists every halt of the merged
  engine.

**Step 2. A fix shows that its symptom is gone, or it is not made** (R3, R4, R8; decision D2).

- 2a. `defer` means record. A minor finding on a passing rung goes to the ledger and the voyage report, and no
  improver starts. The `TRIVIAL_DIRECT_FIX` path goes away.
- 2b. A material finding is admitted to a fix only if it names its symptom as a count a script can take from the
  run's records: a dossier signal, or a few lines of script kept with the finding.
- 2c. After the fix, the next run of the same case takes the count again, and the engine appends a ledger event
  with the fix commit and the result (`gone`, `came back`, `not reached`). `reviewer_view` lists only records
  that are not `gone`. The voyage report shows before and after for every fix.
- Check: hermetic tests with mocked sessions; then one live voyage on `hello` and `battleship` whose report has
  a before and an after count for each fix it made.

**Step 3. Measure the current ShipLoop on the two drivers it is meant for** (R1, R2, R7; routine once Step 1 is
in). `hello` and `battleship`, three runs each, on Sonnet at medium and Sol at medium: 12 runs. Record minutes,
turns and packet characters per stage (`packets.py` reads a finished run; no model). The decision it serves is
Step 4: if minutes and turns are at or under the October and November rows of the same case and model family
and the held-out acceptance holds, the growth cost nothing there and Step 4 is dropped; if they are over, Step 4
goes ahead with these runs as its baseline. With it: the engine appends each voyage run to the repository's
`baselines.jsonl`, and the two stale size tables are measured again or removed.

**Step 4. Cut the fixed cost of a run, if Step 3 shows one** (R1, R2; decision D4, a product trade-off). First
candidates: fewer stages for small work, and the text added to the `spec`, `plan` and `test` packets since
11-18. One cut at a time, kept only if the games' held-out acceptance and mutation results hold on both drivers.

**Step 5. Sail's defaults** (Findings 4 to 6 above, R7; decisions D3, D5, D6). Delivery off unless asked for,
with the release cut in the voyage's own worktree. The subject is the driver under test; the judge and the
improver come from a different model family. A rejected fix on a passing rung is rolled back and recorded, and
the voyage sails on. Ctrl-C stops the session that is running.

**Step 6. Stop what was left running, and find why** (state 4; decision D7). The 60 fixture servers and 17 Hubs
are stopped at the owner's word. Then read why a Hub outlives its runs: ShipLoop's card says the Hub it starts
is stopped when every run is done.

### Decisions for the owner, as of 2026-12-06

- **D1. Merge the two lines** (Step 1b). It publishes another session's three commits, so it needs the owner's
  yes. Recommended: yes, after the running voyage ends, done in one session with the other told to pull.
- **D2. The rule for a fix on a passing rung** (decision 1 of 12-04). Recommended: Step 2 as written, which is
  option (c) for minor findings and option (b) for material ones.
- **D3. Delivery off by default** (decision 2 of 12-04). Recommended: yes.
- **D4. Whether to cut ShipLoop's fixed cost**, if Step 3 shows it. Decide on Step 3's numbers.
- **D5. Roles.** Recommended: voyages run on Sonnet at medium and Sol at medium as subject; judge and improver
  on Opus (the owner's words of 2026-11-22 for fixes and judgment). The Antigravity default of 11-25 becomes one
  more driver, not the only one.
- **D6. A rejected fix sails on; Ctrl-C stops the running session** (decisions 3 and 4 of 12-04). Recommended:
  yes to both.
- **D7. Stop the leftover servers** (Step 6).

Not looked at in this review: the quality of what ShipLoop builds (the Ratchet comparison of 11-22 is the last
reading of that), the hosted `cloudybot` rung, and the brownfield voyages, none of which a voyage has run.

## 2026-12-07: the voyage finished; what it adds to the review

The owner, 2026-12-07 about 11:50 PST: the run should be done; fold in anything it adds. Again nothing was run:
one more read-only census (Opus) went over the finished voyage, kept whole as
`docs/sail-shiploop-evidence/review-2026-12-06/voyage-fix-effect-2026-12-07.md`; the per-run numbers and the
final state were taken again by `recount.py` (`recount-after-voyage.txt`). Marks as in the entry above.

**What happened.** `sail-first2-20261206-2110` ended `PASS` at 02:22 PST after 312.5 minutes: four graded runs,
three fixes, no delivery (`--worktree-only`). At 07:59 its branch was fast-forwarded into the canonical checkout's
local `main` (reflog), which is now 10 commits ahead of `origin/main` and 3 behind, with five change notes not
released (four for ShipLoop, one for sail-shiploop). A trial merge still conflicts in the same two files.

| Run | Minutes | Turns | Terminal outputs cut | CLI refusals | Then |
| --- | --- | --- | --- | --- | --- |
| hello c1 | 20.7 | 178 | 25 | 1 | trivial fix F1 `00b38934879b1311f95ecd444e15d8f859ec76a9` |
| battleship c1 | 32.7 | 240 | 34 | 5 | fix F2 `68fbf0680ec7ce419123d55a2cec009cfa87542d` |
| battleship c2 | 38.4 | 269 | 44 | 5 | fix F3 `59d22b19cc7f71528945aa39ed860e672a3ae276` |
| battleship c3 | 43.5 | 314 | 48 | 6 | no admitted finding; advance; `PASS` |

**A1 (survey, counted by hand): on the symptom each one cited, the fixes that were reached held.**

| Fix | Symptom counted | Run that drew it | Later runs | Result |
| --- | --- | --- | --- | --- |
| F1, a check changed, no text | `check` refuses assumption evidence that ends in `#anchor` | 1 refusal | no later draft used such a suffix | not reached |
| F2, text only | the model writes a file under the run's `loops/` folder | 1 (after a lost context) | 0 and 0 | gone |
| F3, text only | `check` refuses a step-plan concern row | 2 | 0 | gone |

With the ten symptoms of the 12-04 table that makes thirteen: 7 gone, 2 came back, 4 not reached, each on one
run before and one or two after. F2's symptom is the one that came back in voyage 3 after an earlier text fix,
and in cycle 3 the model opened no loop file at all after its lost context, so the new sentence may not be the
reason. So the part of R3 that says nothing is known about the fixes is too strong: counted by hand, most hold on
the next run. What stands is that the engine does not count.

**A2 (read): the engine's "verified" is not that count.** `_mark_case_defects` sets every recorded defect of a
case to `verified` when a cycle's triage is `PASS_ADVANCE`, and `_apply_pending_fix` does the same right after a
trivial fix, before any run. No number from the later run enters. The closing audit's health row reads the last
cycle only (`holistic.py`, `attempts[-1]`), so it shows no script edit for `battleship` although cycle 1 had the
one hard-invariant signal of the voyage.

**A3 (recount): no measure of the run as a whole got better across the three `battleship` cycles.** Minutes,
turns and cut outputs rose each cycle (table above). These are single runs, and voyage 3's `battleship` runs
ranged over 33.9 to 40.3 minutes and 186 to 277 turns, so this does not show the fixes did harm; it shows that a
voyage can end `PASS` and "verified" while every number it records moves the other way.

**A4 (survey): every cut output is an Until Loop reply, and the loop may not change that code.** All 25, 34, 44
and 48 are replies of `until_loop_ephemeral.py` (`start`, `next`, `done`), 10.3 to 21.8 KB each, cut by the host
at about 10,240 characters. Each run then lost its context at 503K to 511K tokens (five times in four runs), and
F2's symptom followed one such loss. The reviewer raised it in all four cycles and the judge sent it to the
owner four times: the script is in `skills/improve/runtime/until-loop/`, and the improver may change only
`skills/shiploop/`. The 8 KB envelope of 11-30 covers ShipLoop's packets, not these replies. The dossier books 3
to 7 of them per run to `shiploop check` because it reads commands from `events.jsonl`, which cuts them at 513
characters.

**A5 (survey, from file times): where the 312.5 minutes went.** Case runs 135.6; review and judgment 70.4, of
which 10.3 on a review that returned no JSON; the three improver sessions 38.2; verification 22.0; and 37.4 on a
repair session that changed nothing, started because the quick tier failed once on a timeout in `shiploop-lint`
and passed untouched on the second try. The state file records neither that failure nor the repair session.

**A6 (recount): the state file ended right.** Three fixes, with statuses and commits that match the branch. The
gap of R5 is a window (about an hour on the first rung) and not a lasting loss; what a hard kill inside it does
is unchanged.

**A7 (survey; the symlink read):**

- Each run's `home/.gemini` is a symlink to the owner's real `~/.gemini`, where the host keeps the full
  transcript in pieces; the run folder holds only `events.jsonl`. The helper scripts of 12-04 find nothing in
  these runs.
- The harness's mutation scorer still counts check scripts (`scripts/browser-check.js`,
  `scripts/live-http-check.js`) as product source, which by the reviewer's figures lowered `battleship`'s ratio
  by 9.9 points in cycle 2 and 32.8 in cycle 3. `ba3a9ba958e31e073e0b1fa32c92ba21a033559b` covered only names
  with `e2e` or `smoke`. The record is LR-20261203-7e4d11, raised again twice.
- One more Hub server, started 00:46 from a `shiploop-consumer-cli` temp folder while the third fix was being
  verified, was still running at noon: a suite of the quick tier leaves it behind.

### What changes in the plan

- **Step 0 is over.** Step 1b now merges ten local commits, and D1 covers all ten.
- **Step 2 stands, with better grounds.** The count it asks for existed for all three fixes (a dossier signal
  for F2, a line in ShipLoop's own trace for F1 and F3), so 2b costs the reviewer one field. Added: `verified`
  is set from that count, the closing audit reads every cycle, and after a red verification the failed suite is
  run once more before a repair session starts (A5).
- **New Step 4a, which does not wait for Step 3: Until Loop replies fit the host's limit**, the way packets do
  since 11-30 (a short reply, the rest in a file the reply names). It is the model case for Step 2: the count is
  25 to 48 per run today, and the check is that it reaches 0 on `hello` and `battleship` with turns no higher.
  With it, the dossier sorts cut outputs from a source that is not cut. Decision D8.
- **Step 5 adds:** a run on this host keeps a copy of its full transcript in its own folder, and the mutation
  scorer leaves check scripts out.
- **Step 6 adds** the Hub of A7; the `shiploop-consumer-cli` suite is the first place to read.

### Decisions for the owner, as of 2026-12-07

D1 to D7 as above, with D1 now covering ten commits. One more:

- **D8. Shorten Until Loop's replies** (Step 4a). It changes a loop ShipLoop depends on and reaches outside
  `skills/shiploop/`, so it is the owner's. Recommended: yes; it is the one signal present in all 15 voyage runs
  on record (25 to 48 a run), and the only one with a count that a single change should take to zero.

## 2026-12-07: do we judge what ShipLoop builds? A first outcome look, and what it adds to the plan

The owner, 2026-12-07 afternoon: "are we critiquing the ship loop properly? Is there anything more that we could
do at the end of it to retrospectively look back and say: 'Did the outcome elicit some sort of behavior that we
would like to change in ship loop that would manifest it generically in the ship loop change, but then create the
outcome that we were really looking for?'" The owner is not sure the criteria are right ("Does this have a
modern look and feel?", "technology choices, implementation choices"), asks what in ShipLoop's prompts or set-up
should have been different, and wants the answer added to the plan. This fills the gap the entry of 12-06 named in its
last line (the quality of what ShipLoop builds was not looked at).

**How it was done.** No ShipLoop run, no session of the E2E, no test tier. Two read-only agents: a survey (Opus)
of what ShipLoop's prompts and the E2E's reviewer, judge, standing spec and graders say about the built product,
and a census by script (Sonnet) of the nine game builds the last two voyages left on disk; both reports are kept
whole. The reviewing session then copied the tracked files of four of the nine builds to a scratch folder,
started each on a local port, opened it in a browser at 800 and at 375 pixels wide, in light and in dark, played
moves, and stopped one server under its open page. The four servers were stopped again. Marks: (rendered) seen
in the browser by the reviewing session; (recount), (read) and (survey) as in the entries above. Evidence:
`docs/sail-shiploop-evidence/outcome-2026-12-07/` (the two reports, the census scripts and their list of
folders, seven images in `captures/`).

Terms used below.

- *Outcome*: what a run leaves for the requester: the product, its tests and its documents.
- *Outcome look*: using the product as its requester would and reading it as its next maintainer would, against
  a list of points that each have a yes or a no.
- *Link*: one place in ShipLoop's chain where a quality point can be lost. The chain is: asked (a packet or a
  guide says it), written (the build's spec or a decision records it), observed (the build's own check really
  looks at it), closed (acceptance closes on that evidence), told (the delivered documents say it).
- *The nine builds*: Battleship of cycles 1 to 3 of `sail-first2-20261206-2110` (A1 to A3), and Battleship and
  Checkers of cycles 1 to 3 of `sail-pass-20261202-135838` (B1 to B3, K1 to K3). One Antigravity model built
  all nine.

### Findings

**Q1 (read; the counts are the survey's): the loop judges how ShipLoop ran. Nothing looks at what it built.**

- This is by design. The E2E's standing spec (`test/shiploop_e2e/SPEC.md`, Purpose, since
  `fa87ee3e22bdd6d1126635cbca146ed18d6d100d` of 09-27) says: "The E2E loop exists to verify that engine and how
  it behaves, not the product a run happens to build", and "A product defect matters only as evidence about
  ShipLoop." The owner's rule of 10-08 says the same: the games are examples of the SDLC and are never tuned
  for.
- The second quoted sentence has no instrument. The graded checks test the sentences of the request (page
  title, API answers, one whole game played by script), plus the mutation ratio and held-out API checks. The
  reviewer is handed the product folder as a path and has one lens that touches it ("Inspect the delivered code
  against ShipLoop's Code craft guidance"); it is not asked to start the product, open its page, or read its
  documents as a user would. The judge may not add findings. None of `quality.py`, `fidelity.py`,
  `audit_probes.py`, `purpose_check.py` or the dossier renders a page, keeps an image, or reads the code for
  its structure or its technology.
- In counts: of the 16 discoveries in the four valid reviews of the last voyage, 11 are about ShipLoop's process
  or command line, 4 about the harness and none about the product (two come near: stale notes left in two
  delivered files, and the mutation gate passing over page code held in a string). Of 40 ledger records, 33 are
  about process, 7 about the harness, none about look, technology or documents. All 15 voyage runs pass every
  check.
- So the answer to the owner's first question is: half. How ShipLoop ran is critiqued in detail. What it built
  is checked against the literal sentences of the request and no further, and no step asks what the outcome
  says about ShipLoop.

**Q2 (read; rendered): ShipLoop does ask for a designed interface, and where it lists a point the builds
deliver it.**

- The owner's request of 10-28 ("an extra fancy UI ... update the prompt template with that") has been in the
  spec stage since `5a65d62cf65c3cfacdae456170db9b256cebce4e` (10-29). Duty 6 of the spec packet asks for "a
  deliberately designed, polished interface, not unstyled scaffolding, with observable criteria": a visual
  system with a light and a dark theme; designed empty, loading and error states; a narrow and a wide layout
  "with no horizontal overflow"; "visible focus states and WCAG AA contrast"; motion "honoring reduced motion";
  one icon set. The look is the owner's direction of 11-05 (`72e1b8269687134b95b3f2b9960b33dcb03e476b`):
  `references/platforms/ui.md`, section "Light expressive starting point", "Target the light Google Gemini look
  and feel using Material 3 Expressive principles". Product-acceptance adds: "A UI criterion closes only on the
  rendered interface, captured in both themes and at both widths", and test-spec asks for a case that observes
  it so, "(a contrast measurement, an overflow check, a focus-state capture)".
- The games' request has no word on appearance. All nine builds cite that guide section in their spec, and all
  nine have (survey): a viewport setting, headings, a native button for every square inside a grid role with a
  spoken label, a live status line, focus rules, a reduced-motion rule, 24 to 66 colour and spacing variables,
  a dark theme (eight follow the system setting, one only its own switch), no `var`, no page text set through
  `innerHTML`, a cap on request size, and 404 and 400 answers.
- (rendered) No sideways scrolling at 375 pixels in 4 of 4. Dark when the system is dark in 3 of 3. Lowest text
  contrast on the one page measured, in dark: 5.7 to 1, where the standard asks 4.5. A failed request shows a
  red banner in the one page tried.
- So the rule of 10-28 works: a request that says nothing about design gets a consistent, designed page. The
  pages also look alike (light tonal cards, the system font, one blue accent), which is what the guide names.

**Q3: what a requester would still have wanted, each traced to the first link where it was lost.** Counts are
builds, of nine unless said.

| # | In the product | Seen in | First link lost | What it says about ShipLoop |
| --- | --- | --- | --- | --- |
| O1 | The spec promises "WCAG AA contrast"; nothing measures it, and no build keeps an image of its page | the spec names it in 8; a contrast calculation in the code or tests of 1; an image in 0 (recount) | observed: each build's own browser check reads page width, the theme attribute and focus. Acceptance closed on that check: in A3 its result (3,106 bytes, read) names `browser-check` once and has no word of contrast, themes, widths or a capture | the one family of requirements where "a script check is the evidence" (S-9) is not applied |
| O2 | At phone width the Battleship squares are 23 and 28 pixels across; the accessibility standard's minimum for a control is 24 | 2 of 2 measured (rendered) | asked: the listed point is "no horizontal overflow", and shrinking the squares meets it | a point missing from the list |
| O3 | A failed request shows the browser's own exception text ("Move request failed: Failed to fetch"); spoken labels and help text count rows from 0 ("Row 0 column 0", "rows (0–2)") | the exception text is put into the status line in 5 by code, 1 of them adds what to do (survey); shown in 1 of 1 tried; rows from 0 in 1 of 4 (rendered) | asked: "designed ... error states" is met by a red banner | a point missing: what the words say |
| O4 | One request, two structures: the page is a file in 5 builds and a string inside a JavaScript file in 4. In those 4 no test can load the page's code; in one run the mutation gate passed over all 23 changed lines for that reason (a reviewer finding of the voyage) | 4 (survey; A3 read) | written: recorded as a decision with a reason ("zero static asset dependencies") and never weighed against testing | a choice left to chance, with a measured cost |
| O5 | Every game ever started stays in memory | 4; the other 5 cap at 1,000 and list the cap among their defaults (survey) | asked: no packet line; the `scale` and `performance` concern rows only have to be present | a choice left to chance |
| O6 | Arrow keys move over the board in 5; in 4 the keyboard path is up to 100 presses of Tab | 4 (survey) | asked: "keyboard paths for frequent actions" is in the guide, which reaches the builder as a path; the stage text lists only "visible focus states" | a point missing from the list |
| O7 | The 3 to 6 choices each build made for the requester, each with the alternative it turned down, are in the run's `state.md` and not in what is delivered. `docs/shiploop/` holds ShipLoop's own working files; in one build two of them still carry notes reading "open" (a reviewer finding) | 9 (survey) | told | the `document` stage: the step recommended on 11-22 and not built |
| O8 | Technology choice cannot be judged: both requests fix it ("Node.js ... no npm dependencies") | n/a | n/a | the cases do not probe it. ShipLoop has no line asking the builder to check that a technology it picks is current (survey: none found), and its page of framework facts is dated 09-26 |

**Q4: the criteria the owner asked for.** "Modern" has no yes or no. Each point below does, from the product
itself, and family B holds ShipLoop to its own word instead of to a taste.

- A. *Does what the request says.* Exists today: the checks, the held-out acceptance, the mutation ratio.
- B. *Keeps its own word.* Every non-functional requirement the build's spec wrote down is met, and something
  kept shows it: a measured number, an image. This is the family that most directly judges ShipLoop.
- C. *Usable as delivered.* At a narrow and at a wide width nothing scrolls sideways and no control is under
  24 pixels; both themes, following the system setting; text contrast measured; focus visible, and a keyboard
  path for the main action; empty, loading, error and success states exist; an error says what happened and
  what to do, in the user's words; no internal names or numbering in text the user reads; motion stops under
  reduced motion.
- D. *Choices.* Each choice the request left open is recorded with its reason and the alternative. A technology
  the builder picked is one its maker supports today, with the version, the source and the date it was looked
  up. Nothing the platform's current documentation marks as deprecated. (This is "modern" in a form that can
  be checked.)
- E. *Maintainable.* Code that runs in the product is in files its tests can load; anything that grows has a
  bound; input sizes are capped and errors mapped; the tests fail when behaviour is broken (exists: mutation).
- F. *Told.* From the delivered documents a stranger can install, run and use the product; the choices made for
  them are listed; limits are stated; nothing is stale.
- G. *Even across builds.* For one request built several times, which points of B to F differ. A point that
  differs is one ShipLoop leaves to chance (O4, O5, O6).

Not on the list: taste. Whether the look is the one wanted is the owner's (D11). What the E2E can check is that
builds follow the look ShipLoop names.

**Q5: what this says about ShipLoop's prompts and set-up.**

- ShipLoop asks for interface quality in prose at five stages (spec, plan, step-plan, test-spec,
  product-acceptance) and checks none of it by script. That was decided
  on 10-28: "P4's criteria are prompt text and no gate checks them, by design (B7)"
  (`docs/shiploop-planning-speed-and-caps-plan-2026-10-28.md`). The builder writes its own page check and
  acceptance closes on it (O1).
- Where the guide and the stage text differ, the builds follow the stage text. The guide asks for "expressive
  animated transitions between states" and calls "a plain, static, form-and-button screen" unfinished; the
  spec packet says "motion only where it explains a change". The nine builds have 2 to 4 transitions each and
  no `@keyframes` (survey).
- The comparison with Ratchet of 11-22 (`docs/ratchet-vs-shiploop-journal.md`) already measured where a look
  helps: a look built into ShipLoop, two versions tried, gave no gain; ShipLoop followed by one outside look and
  one fix by a strong fixer was level with the rival at under half the time, and "the gain ... was mostly the
  strong fixer and the document it wrote, not the look". So the first place for an outcome look is the E2E,
  where it judges ShipLoop. Its candidate branch `shiploop-look-f586c6` stays unproposed.
- Candidates for ShipLoop, none made, each generic:
  - C1. Three points added to the spec packet's interface list: no control under the standard's minimum size
    at the narrow width; an error says what happened and what to do, and text the user reads carries no
    internal names or numbering; the main action has a keyboard path. Predicted: O2, O3 and O6 fall.
  - C2. Evidence for interface points that a script can see: the acceptance result names a kept file per point
    (an image, a measured number) and the script checks the file is there. This reverses B7.
  - C3. The delivered README gets the choices made for the requester and how to run and use the product (O7).
    The script already holds the `defaults` list, so it can write that section itself, with no new packet text.
  - C4. Code that runs in the product is kept where its tests can load it (a Code craft line), or the test
    stage's gate refuses changed lines it cannot reach (the reviewer's own proposal).
  - C5. One rule on motion and interactivity where the guide and the stage text now differ.
  - C6. A technology the builder picks is recorded with the version checked as current, the source and the
    date. It cannot be measured before a case leaves the technology open.
  - Not a candidate: a look stage inside ShipLoop (measured on 11-22, no gain).

### What changes in the plan

**New Step 7. Judge what was built, and trace each shortfall to the link that lost it** (Q1 to Q5; decisions D9
to D12).

- 7a. Done by hand in this entry: nine builds, the table of Q3.
- 7b. Words only (D9): an "Outcome" section in the E2E's standing spec with the list of Q4, and a reviewer lens
  to match ("use the product as its requester would; for each shortfall name the first link that lost it").
  Two guards keep the purpose of 09-27: a shortfall is reported as the link ShipLoop lost, never as a fix to
  the product; and only when at least two builds of a request show it.
- 7c. An outcome look by script in the E2E, after grading and with no model session. From the product's files:
  the counts of the census. For a case that needs a browser, from the rendered page at a wide and a narrow
  width in both themes: sideways scroll, the smallest control, the lowest text contrast, visible focus, what
  the page shows when a request fails; images kept in the run folder. The numbers go into the run's metrics
  and into the dossier as outcome signals. A start exists and nothing calls it:
  `test/shiploop_e2e/stage_suite/ui_browser_observer.cjs` (`88a218d8933e3c9d9e520c66043498ade5b43113`) drives a
  browser over four views, measures squares and sideways scroll, keeps images and proves itself on planted
  defects, but knows the element names of one fixture only. Checks, in this order: it gives this entry's hand
  counts on the nine saved builds; then each measure fails on a copy of a passing build with that defect
  planted (the rule learned on 11-21: a new yardstick is calibrated on several independent builds before one
  of its numbers is trusted).
- 7d. The reviewer is handed the outcome numbers and the images, and is a model that reads images and did not
  build the product (D5 gains this reason).
- 7e. Outcome counts are countable symptoms in the sense of Step 2. A change to ShipLoop for an outcome
  shortfall is admitted with its count, and the count is taken again on the next builds.
- 7f. Step 3's twelve runs on Sonnet at medium and Sol at medium get the outcome look at no extra run. That is
  the first reading of what ShipLoop builds on the two drivers it is meant for, and it decides C1 to C6: a
  candidate whose shortfall does not show there is dropped.
- 7g. Cases. One request that leaves the technology open (family D, C6). And checks for the three `roundtable`
  cases: their requests already ask about look and accessibility, and none of their checks has such a line
  (recount over `cases.json`: 32 cases, design words in the request of 4, in the checks of 0).

7b and 7c need no change to ShipLoop and no model run; 7c is code and is tried on the saved builds first.

### Decisions for the owner, added 2026-12-07

D1 to D8 as above. Four more:

- **D9. The E2E judges what was built, as evidence about ShipLoop** (7b to 7d). It changes what the standing
  spec says the loop looks at. Recommended: yes, with the two guards of 7b.
- **D10. Points added to ShipLoop's interface list (C1), and evidence for them (C2).** A change to what ShipLoop
  builds. Recommended: C1 after 7f, for each shortfall that also shows on Sonnet or Sol; C2 not now.
- **D11. The look.** The nine builds follow the direction of 11-05 and look alike. Is that the look wanted, and
  which text rules on motion (C5)? The images are in `captures/`.
- **D12. The delivered README lists the choices made and how to use the product (C3).** Carried from 11-22.
  Recommended: yes, in the form the script writes itself.

C4 and C6 wait for 7f and 7g.

### Limits of this entry

- One model built all nine. For ShipLoop 2.x there is no build on record by Sonnet or by Sol (R1), so every
  count here may be that model's habit.
- Two requests, and both fix the technology.
- Rendered: 4 of 9. Contrast was measured on one page in one theme, control size on two pages, the
  failed-request state on one. The acceptance result was read in one run.
- The census counts are pattern counts over source text and were not taken again, except O1's.
- Taste was not judged. One reading that is not a count: the two Battleship pages seen lack the "one memorable,
  useful visual signature" the guide asks for (a pale grid, a dot for a miss, a cross for a hit), where the
  Checkers pages have a framed board.
- An untracked folder in the canonical checkout, `test/experiments/jev_calibration/` (files of 11-22), holds an
  experiment that calibrates a model as a judge of page images. It bears on 7d. It is not this session's and
  was not touched.
