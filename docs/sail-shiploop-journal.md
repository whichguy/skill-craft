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

## 2026-12-07: can a run be audited from its records, and do the builds' own tests notice a broken behaviour?

The owner, 2026-12-07 afternoon, after the entry above: "Are we using the journal effectively enough with the
JSONL, or is there something more we should do to make it more effective to audit what was going on?" and "I'd
also like to deeply consider whether or not we add enough test cases that were actually created to validate in
ShipLoop how the behavior should be tested and validated. Again, unit, mock, and system tests, all included. Look
at the outcomes of the ShipLoop itself and determine if we need to expand any of the prompts to make more
effective or better-organized test cases for validating some of these outcomes. Add these to the pending
improvements list."

**How the two questions were read.** "The journal with the JSONL" is every record that lets someone say
afterwards what happened in a run and in a voyage: ShipLoop's run records (`RUN/trace.jsonl` and the files it
joins), the harness's capture of the host's stream (`events.jsonl`), the voyage's state and its ledger
(`test/shiploop_e2e/learning-records.jsonl`), and the learning journal the engine appends to in each cycle
(`test/shiploop_e2e/LEARNINGS.md`). "The test cases actually created" are the tests ShipLoop's runs wrote for the
products they built, judged from those products and from the run records, not from the prompts.

**State at 13:00 PST (read).** While this entry was written, another session worked in the canonical checkout.
None of it is this session's and none was touched.

- It committed `438927e365987071c275aa0a998d413f5e8ba1de` at 12:50 on the local `main` (not on `origin`): Until
  Loop's replies no longer repeat their own fields, and a reply over 8,500 bytes points to its receipt file. Its
  message reports a replay over the last voyage's saved runs: 0 of 88 final replies over 10 KiB, from a largest
  of 12,797 bytes, and names a live run on Antigravity as still to do. This is Step 4a (D8) of this plan, done
  by that session.
- Uncommitted there at 13:00: a change note `changes/shiploop/embedded-script-mutation-and-ui-module-seams.md`
  with 392 added lines in `shiploop_mutation.py` (mutants inside a page script held in a string), one line in
  `references/platforms/ui.md` (page logic in files a test can import, where the runtime serves files) and one
  line in the test-spec duty (the shape of the `mock` field). This is candidate C4 of the entry above, and it
  meets finding T4 below.
- The local `main` is 11 ahead of and 3 behind `origin/main`. No voyage was running.

**How it was done.** No ShipLoop run and no E2E session. Three read-only surveys by Opus agents, each report kept
whole: the records of a run and a voyage, who reads each, and a drill of twelve audit questions on one run
(`audit-trail-2026-12-07/audit-trail-survey.md`); what ShipLoop's packets and guides ask about tests, what its
scripts enforce and what earlier studies measured (`tests-2026-12-07/what-shiploop-asks-about-tests.md`); and a
census, case by case, of the tests in the nine builds (`tests-2026-12-07/test-census.md`, with its scripts).
Then one check that runs code: ten defects planted one at a time in copies of four builds, registered and
committed before the first was planted (`tests-2026-12-07/planted-defects-registration.md`,
`197dc72a5004993f3d68d68f165d020a7b668e2f`). Marks as above; (survey) claims that the reviewing session read
again are marked (read) or (recount) instead. Evidence: `docs/sail-shiploop-evidence/audit-trail-2026-12-07/`
and `docs/sail-shiploop-evidence/tests-2026-12-07/`.

### Part 1. The audit trail

The drill asked twelve questions of one run, Battleship cycle 1 of `sail-first2-20261206-2110`, the way someone
would after a surprise: which packet the model was given first at one stage and whether it read all of it;
which commands it ran and which files it changed in one action; what each refusal said and cost; how many passes
each loop took; minutes and turns per stage and per role; whether context was lost and what was read again
after; one finding followed to its fix and to its symptom on the next run; what the improver session did; what
happened at the failed first check of a fix; which commit and plugin each cycle ran; the product's test results;
host, model and effort per role.

**J1 (survey; the trace row and its reader read). ShipLoop's own side of a run is recorded well, and its records
join by id.** `RUN/trace.jsonl` has one line for every packet handed over (size, the part printed, a hash, and a
kept copy under `packets/sent/`), every command (exit code, milliseconds, the refusal text up to 4,000
characters, the stage before and after), and every hook (host, session, model, effort). The action id on each
line joins it to the result file, to the test receipts and to the loop files. `shiploop trace` reads it into a
digest (16,388 characters for this run). The design is of 10-25 ("Markdown decides, JSONL remembers") and it
holds: of the twelve questions, the three about ShipLoop's own side (minutes per stage, commit and plugin per
cycle, the product's test results) are answered in full from the run folder, and a finding is followed to its
fix by ids through six files.

**J2 (recount). The model's side of a run is not in the run folder.** What the model did between two packets is
in `events.jsonl`, the harness's capture of the host's stream. On Antigravity that file has no time and no
action id on any of its 1,422 rows; a command longer than 512 characters is cut (53 of 132 in cycle 1, 67 of
206 in cycle 3, survey); a file written or edited keeps its path and not its content; a file read keeps "238
lines, 35194 bytes" and not what was shown; and there is no row for the host compacting the context. The full
record exists, in one file per session that the host keeps for itself:
`~/.gemini/antigravity-cli/brain/<session>/.system_generated/logs/transcript_full.jsonl` (598 lines, 2,628,854
bytes for this run: a time on every step, whole arguments, and the summary the host wrote when it compacted).
Nothing copies it and no code reads it; the run folder reaches it only because the run's `home/.gemini` is a
link to the real folder. This corrects the entry of this morning, which said the transcript is "in pieces": it
is one file, and only outputs over 10 KB sit in pieces beside it. Five of the twelve questions need that file.
The sharpest (survey): the context was compacted at 06:32:15Z, the second ShipLoop logged a refused mutation
check; afterwards the model wrote the loop's done file by hand instead of reading its packet again. That is the
breach the voyage's first fix answered. From the run folder the compaction is only a drop in a token count
(511,060 to 21,871), and its place next to the breach cannot be seen.

**J3 (survey). The two streams share no key.** A host event has no time and no action id, so it joins to
ShipLoop's records only through `timeline.jsonl` (a line number and a time) or by matching text. The cost of
refusal 1 (14 turns, 24 tool calls) was found by clock and command text.

**J4 (recount). A fix leaves less record than the run it fixes.** A fix record in `voyage-state.json` has eight
keys (`changed`, `commit`, `fix_plan`, `mode`, `pre_fix_sha`, `status`, `strict`, `verification`): no host, no
model, no minutes, and only the last verification. The third fix of the voyage failed its first check
(`stages/battleship-c2/nontrivial-fix/verify-1/quick_tier.log`, two FAIL lines) and was mended by a repair
session; the state file names `verify-2` and has the word "repair" nowhere, and the voyage log does not
mention it (nor does the learning entry, survey). The repair session was given the last 40 lines of the failing log, and the line naming
the failed test is 77 lines from its end (survey).

**J5 (recount). Nothing closes a record.** The ledger has seven kinds of event (opened 64, admitted 17, owner
16, deferred 9, decided 5, verdict 5, predicted 4) and none for "fixed" or "the symptom is gone". The Until Loop
record `ca22c4` was opened four times in one night, each time under a new title, as its count grew from 25 to
34, 44 and 48. This is the ledger side of the finding of 12-06 that "verified" counts nothing.

**J6 (recount). The learning journal is written for no reader and joins to nothing by id.** `LEARNINGS.md` is
1,532,052 bytes under 280 headings. The engine appends an entry each cycle. No code reads its text (the release
script reads only when it was last committed). An entry reaches the next reviewer once, as a commit message,
while it is among the last three (two in cycle 2's prompt, one in cycle 3's). The entry of cycle 1 (23,905
bytes) names the build commit and the reviewer's finding ids; it does not name the voyage, the run folder or
the ledger record that cycle opened (`c358f4`: 0 mentions; the older `ca22c4`: 8). Headings repeat from one
voyage to the next ("E2E iteration 1 learnings (battleship, antigravity)"). A script can tie an entry to its
records only through `git log`.

**J7. Readers that are blind or wrong** (code of the other line; reported here, not touched).

- (read) The dossier's count of stages done twice can never be more than zero. `_rework_loops` in
  `test/shiploop_e2e/sail_lib/dossier.py` counts a line only when its `stage` is a string and reads the work
  item from `workitem`; a trace line has `stage` as a pair (`["intake","discovery"]`) and the work item under
  `item`. Every "rework_loops=0" in a dossier is this.
- (recount) `flow.json` says no packet was ever read: `reads` is empty in 35 of 35 phases, because the host's
  read events carry no content.
- (survey) The dossier names "edit tool" for the breach at event 612, which was a file write.
- (read; survey for today's size) The ledger view handed to the reviewer is capped at 6,000 characters and
  already ends "4 more lines not shown", in a prompt of 220,573 bytes of which the standing spec is 167,314.
- (recount) `shiploop trace` is handed to no role: 0 mentions in the reviewer prompts of cycles 2 and 3. The
  reviewer gets the trace as a path.
- (recount) How many passes a loop took is not kept. `RUN/until-loop/` is empty at the end of the run, and each
  loop's last file says pass 1 (survey).

**The answer to the first question.** ShipLoop's JSONL is used well for what it holds. Five things are missing
for an audit: the model's side of the run is not kept with the run; the two streams have no shared key; a fix
keeps less than a run; nothing records that a finding was closed; and the learning journal has no reader and no
ids. Each is a change to the harness or the engine. A sixth, how many passes a loop took, is in Until Loop.

### Part 2. The tests the builds wrote

Terms. *Default run*: the product's own test command, a bare `node --test`. *Level* of a case: unit (one
function, no input or output), component (the HTTP handler or the page's code inside the test process), system
(the real server started as its own process), browser (a real headless Chrome), text (the test matches the
source text and runs none of it). *Double*: anything a test puts in place of a real dependency (a fixed random
source, a made-up page tree, a stubbed request).

**T1 (survey; the checks read). ShipLoop already asks for every kind of test the owner names, and scripts check
much of it.** The test-strategy stage records the levels a project will use (`test_layers`: unit, component,
e2e) and the command of each. The test-spec stage plans numbered cases, each tied to a requirement and a
criterion, with what to observe, and "a case whose code calls a dependency ... names the mock it runs against"
(since `3c904e64c2212d6d809c53aacaf34ded9fbd7d5a`, 10-29). The system-test stages write and run a catalogue of
system cases. By script: the tests ran and their count is above zero; every planned case id appears in a
focused command; every criterion has an id; the new tests fail on the code before the change; eight sampled
mutants of the changed lines are run and a survivor needs a recorded reason (`MUTANT_SAMPLE = 8`); a case that
needs the host (a browser) may not sit in the default run (`host-dependent-in-default-suite`, owner-approved,
`ba908889db845f7dbccf8091071f2e7f2561e205`, 10-08). Earlier measured studies say where more words did not help:
more prose, more context and hints in the test packet did not raise the share of mutants killed (E7, 10-30);
the one lever that did, sampling mutants at limits first, moved only checks the request never states, and the
owner skipped it ("Yes, skip D6"); a count over 331 requirements found none left untested without a recorded
reason (10-31); test writing was not moved before the code (SDLC round 4). The test duty has still grown from
680 to 1,128 words since then, through 62 prompt commits, most without a measured outcome (survey).

**T2 (census; five claims read again). What the nine builds wrote.**

| | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Cases, all / in the default run | 11 / 9 | 16 / 15 | 14 / 12 | 17 / 16 | 18 / 16 | 15 / 14 | 14 / 14 | 20 / 17 | 14 / 13 |
| Unit / component / system / browser / text | 4/3/1/1/1 | 7/5/1/1/0 | 5/4/2/1/0 | 7/5/2/1/2 | 6/6/2/1/0 | 7/5/2/1/0 | 5/3/2/1/1 | 11/5/1/3/0 | 6/5/2/1/0 |
| Cases that run the page's code on a made-up page tree | 1 | 2 | 2 | 0 | 3 | 1 | 2 | 0 | 0 |
| Cases with a double | 6 | 7 | 7 | 7 | 12 | 7 | 2 | 1 | 1 |
| Cases that assert an error or a limit | 55% | 56% | 50% | 59% | 56% | 53% | 57% | 55% | 50% |
| Planned case ids found in the code | 9/9 | 15/15 | 8/8 | 14/14 | 14/14 | 13/13 | 13/13 | 20/20 | 13/13 |
| Planned cases with a `mock` field | 0 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| A system case in the default run | no | yes | yes | yes | yes | yes | yes | yes | yes |
| Browser case in the default run | no | no | no | no | no | no | yes | no | no |
| Spec clauses, of 15 read, with no test that runs them | 6 | 3 | 4 | 7 | 6 | 6 | 6 | 6 | 6 |

- Rules and the API are covered in all nine at unit and component level: a repeated shot or an illegal move, a
  move after the game is over, the 413 answer, an unknown route and malformed JSON each have a test that runs
  the code. Every server test takes a free port and closes it.
- Each build has a system case that starts the real server as its own process (in the default run in 8 of 9)
  and a browser case (outside the default run in 8 of 9, as the rule of 10-08 asks). So all three kinds the
  owner names exist in every build. Doubles are mostly a fixed random source and a made-up page tree; a dependency
  made to fail (a request that fails, a store that throws) is rarer: "an error is shown when a request fails"
  is run by a test in 2 of 9.
- The page is the thin layer. In three builds (B-b1, B-k2, B-k3) the default run checks the page's behaviour
  only as text. An example (read): B-b1 `test/server.test.js`, case TC-13 (a), "keeps unfired cells recoverable
  when /api/fire fails", is one `assert.match` of the page's source against the text of its `catch` block.
  Contrast is tested in 0 of 9; reduced motion as text in 7 and not at all in 2.
- The table the build keeps of which test shows which requirement overstates in the same place. A-b1 claims
  "1000-game capacity" for a test that uses a store of two; B-b1 lists its text matches as "component"
  evidence for the interface requirement (survey).
- Organisation. Every planned case is in the code under its id, one `test()` per planned case with about
  twelve assertions each, so the first failed assertion hides the rest of the case. No test name carries a
  requirement id. The plan states the level of a case in 1 of 9 runs.
- One build breaks the rule of 10-08 and nothing noticed. B-k1's README says its browser case needs
  `CHECKERS_BROWSER_E2E=1`; the test file never reads that name (read), so Chrome starts on every default run.
  ShipLoop's check let it through, no reviewer reported it, and the harness's mutation run hit its 600 second
  ceiling there with 45 mutants not run.

**T3 (run by script; four cells run again by the reviewing session, with the same results). Planted defects:
the rules and the API are guarded, and four of six kinds of page defect pass every check the build has.** Ten
defects, each planted alone in a fresh copy of four builds (A-b3, B-b3, B-k3, B-k1), 133 runs, a failing run
run once more; every control was confirmed over HTTP and every page defect by a browser probe written for this
check (contrast 1.1 to 1 after P9, no focus outline after P8, the board 700 pixels wide on a 375 pixel screen
after P7). No plant was redone; one cell does not apply (B-k1's spec has no line on unknown routes). "Default"
is the default run; "other" is every other check the build has, run by hand. Results, the first failing test
of each caught cell, the 40 patches and the driver: `tests-2026-12-07/planted-defects-results.md` and
`tests-2026-12-07/planted-defects/`.

| Defect | Default run | Other checks | Either |
| --- | --- | --- | --- |
| P1 a game rule broken | 4 of 4 | 2 of 4 | 4 of 4 |
| P2 the API accepts a repeated shot or an illegal move | 4 of 4 | 1 of 4 | 4 of 4 |
| P3 an unknown route answers 200 | 3 of 3 | 1 of 3 | 3 of 3 |
| P4 the cap on request size removed | 4 of 4 | 0 of 4 | 4 of 4 |
| P5 a failed request shows nothing | 1 of 4 | 0 of 4 | 1 of 4 |
| P6 the dark theme gone | 3 of 4 | 1 of 4 | 3 of 4 |
| P7 the board wider than a phone screen | 0 of 4 | 0 of 4 | 0 of 4 |
| P8 the focus ring gone | 0 of 4 | 0 of 4 | 0 of 4 |
| P9 text contrast near 1 to 1 | 0 of 4 | 0 of 4 | 0 of 4 |
| P10 a click never reaches the API | 4 of 4 | 4 of 4 | 4 of 4 |

- Controls: 15 of 15 cells caught by the default run. The suites are sound at their core, so reading (d) of
  the registration is out.
- Page defects: 8 of 24 cells caught by the default run, 5 of 24 by the other checks, 8 of 24 by either. The
  other checks add nothing to the default run. This is reading (a): the gap is the page's non-functional lines
  and its error state, and it is not a matter of which command runs what (reading (b)).
- Of the 8 page cells the default run caught, 5 are text matches on the page's source (all three catches of
  the dark palette, by the words `prefers-color-scheme`, and two of the missing request call, by the words
  `/api/fire` and `/api/move`) and 3 run the page. A text match notices that words were deleted and nothing
  else. One build's browser check of the theme reads only an attribute and passed with the dark palette gone
  (B-k3).
- (read) The narrow-width check cannot fail, in the same way in 4 of 4 builds. Each sets a phone-sized screen
  with the browser's phone mode on and asserts `document.documentElement.scrollWidth <= window.innerWidth`. In
  that mode the browser widens its own viewport to fit the content (the probe read an inner width of 723 to
  770 with the board at 700), so both sides grow together; one build also clips the board instead of letting
  the page scroll (B-k1). ShipLoop's stage text asks for "no horizontal overflow", the builder wrote a check
  for it four times, all four runs passed acceptance, and the check passes on a board nearly twice the width
  of the screen.
- The focus ring and the contrast have no check that runs in any of the four. One build keeps what an error
  shows under test (A-b3, on its made-up page tree).

**T4 (census). ShipLoop's two instruments for "can this test fail" do not reach the page.**

- New tests must fail on the code before the change. In the first work item of a run there is no code
  before, so the failure is `MODULE_NOT_FOUND` in all 8 runs that record it (one keeps no record): it shows
  the file is new.
- The mutation check samples eight changed lines and reports 5 to 8 of 8 killed. It skips a page script held
  in a string or in an HTML file: three runs record a later work item as "no mutants: no changed product line
  matched an operator". It has no mutant for a style rule.
- The other session's uncommitted change is the first half of an answer (mutants inside a page script held in
  a string, and a guide line that puts page logic in files a test can import). P5 and P10 are defects of that
  kind. P7, P8 and P9 are style rules, which it does not reach.

**T5 (census). The harness's own yardsticks are blind in the same place, and skewed.**

- Its mutation ratio runs only the default run, lists page scripts as "uncovered" and makes no mutant in a
  page held in a string.
- It also makes mutants in the build's own test and check scripts (17 to 54 sites in six builds; in the
  three with the most, 142 of 157 survive), which halves the ratio of those three: 0.50 to 0.52 over all files against 0.61 to 0.83 on the
  product's files. Known since 12-03 (LR-20261203-7e4d11) and in Step 5 since this morning.
- It did not score B-b1 at all (a test binds port 3000) and left 45 mutants unrun in B-k1 (Chrome on every
  run).
- Battleship has no held-out acceptance, and acceptance is 4 of 4 in all nine builds, so it separates nothing.
- ShipLoop's own check says 5 to 8 of 8 where the harness, on the same product files, says 0.61 to 0.90. The
  survivors the harness finds sit at limits (a body of exactly the cap is tested in 4 of 9), which is the
  pattern of 10-30, where the owner chose not to chase it.

**The answer to the second question.** There are enough tests of the rules and the API, at all three levels the
owner names, and they are organised: every planned case is in the code under its id. Expanding the test packets
with more words on kinds of test is not supported: every kind is already asked for and present, and more words
were measured on 10-30 not to move what tests catch. What the outcomes show instead is one specific hole. The
interface lines of a build's own spec (width, focus, contrast, what an error shows) are asked for at five
stages, written into the spec, "checked" by the builder and passed at acceptance, and a defect in any of them
passes: 1 of 16 cells caught. Words did not close it: the test-spec packet already names "a contrast
measurement, an overflow check, a focus-state capture". What closed the same hole for server code was a script
that plants a defect and refuses when no test fails. So the candidate is to carry that instrument to the page,
not to write more about tests.

### What changes in the plan

**Step 4a is done on the local line** by another session (`438927e365987071c275aa0a998d413f5e8ba1de`), with a
replay as its check. Still owed there: a live run, and the count of cut outputs taken again on the next voyage
(25 to 48 a run before; 0 is the target).

**New Step 8. A run and a voyage can be audited from their own folders** (J1 to J7; decisions D13, D14). The
check for the whole step is the drill: the twelve questions asked of one new run, each answered by a script from
the run and voyage folders alone.

- 8a. When a session ends, the harness copies the host's full transcript into that session's folder and
  `result.json` names it: the subject run (in Step 5 since this morning) and also the reviewer, the judge, the
  improver and a repair session. Check: the five questions that needed `~/.gemini` are answered with that
  folder unreadable.
- 8b. One file per run, in time order, that interleaves ShipLoop's trace lines with the host's steps, each host
  step under the ShipLoop action it falls in. A script writes it after the run from the trace and the
  transcript's own clock. The dossier and the flow page read it in place of `events.jsonl`, and the reviewer is
  handed it with the `shiploop trace` digest in place of two paths. Check: it gives the drill's hand counts
  (refusal 1: 14 turns, 24 tool calls; the compaction inside the test action), and the flow page shows each
  packet read.
- 8c. The voyage state keeps every attempt of a fix: each verification with its result and its log, each repair
  session, and for the improver and a repair session the host, the model, the minutes and the tests they ran.
  The voyage log and the learning entry say when a fix needed a repair. A repair session is handed the failed
  test's name and output, not the last 40 lines of the log.
- 8d. With Step 2c: ledger events for "fixed" and for "counted again", and a finding that returns appends "seen
  again" with its count to its open record. Check: the four reviews that opened `ca22c4`, replayed, give one
  `opened` and three `seen again`.
- 8e. Each learning entry opens with a block of ids (voyage, case, cycle, run folder, build commit, the ledger
  records it opened and touched, the fix commit), and the engine appends one line per entry to an index file
  beside the journal. Check: a script goes from any entry to its run folder and its records and back, without
  `git log`.
- 8f. Three defects in readers, for the session that owns that code or with Step 1b: the dossier's count of
  stages done twice, the flow page's empty `reads`, the dossier's tool name.
- 8g. Until Loop keeps one line per pass in the run folder (D14).

Not proposed: recording the model's own tool calls in ShipLoop's trace. That was left to the host on 10-25, and
8a and 8b give the same without a change to ShipLoop.

**New Step 9. Tests: mend the yardsticks, then carry "a test must be able to fail" to the page** (T1 to T5;
decisions D15, D16).

- 9a. Done in this entry: the census of nine builds and the planted defects on four.
- 9b. The harness's yardsticks, with no change to ShipLoop: the mutation scorer leaves the build's own test and
  check scripts out (Step 5); a build whose default run binds a fixed port or starts a browser is still scored;
  Battleship gets held-out acceptance checks as Checkers has; mutants are made in a page script wherever a test
  can load it.
- 9c. Planted page defects become a number of the outcome look (7c): for each build, how many of the planted
  defects its own checks catch, the default run and the other checks apart. The four that are style rules (P6
  to P9) can be planted by a script in any page; P5 and P10 are fitted by hand today. Step 3's twelve runs on
  Sonnet and Sol are read with it at no extra run (7f): the first reading of whether this hole is one model's
  habit.
- 9d. Candidate for ShipLoop, generic, decided after 9c (D15): the stage's mutation check also plants page
  defects (a style rule removed: the focus rule, the dark palette, the narrow-width rule, a text colour) and
  runs the project's system command against them; a survivor is handled as a surviving mutant is today.
  Predicted: P7, P8 and P9 go from 0 of 4 to caught, and the check that cannot fail is found by the script
  that planted the defect. The cost is a browser run per mutant (0.6 to 4 seconds a run in these four builds).
- 9e. Candidate for ShipLoop, generic, no new packet text beyond one word a case (D16): each planned case
  states its level, and the script writes the table "requirement, its cases, their level, their command" into
  the delivered documents from the plan's rows and the test receipts, in place of the table the builder writes
  by hand. Predicted: a requirement shown only by a text match reads "text" where it reads "component" today.
  No refusal is added.
- 9f. For the session that owns ShipLoop's `host-dependent-in-default-suite` check: B-k1 passed it with a
  browser case in the default run.

Not proposed, each for a recorded reason: more words in the test packets on kinds of test (T1); mutants sampled
at limits first (the owner's skip of 10-30 stands, and the census adds nothing a requester would notice);
browser cases moved into the default run (the rule of 10-08); a fact for the interface guide about the
narrow-width check (it is one stack's fact, and 9d finds the same check by planting).

### Decisions for the owner, added 2026-12-07 (second set)

D1 to D12 as above. D8 has in effect been taken: its change is committed on the local line. Four more:

- **D13. Make a run auditable from its own folder** (8a to 8e). Harness and engine only; no model run.
  Recommended: yes, 8a first, as it is a copy of one file and five of the twelve questions turn on it.
- **D14. Until Loop keeps its passes** (8g). It reaches into the loop the other session has just changed, so it
  goes to that session with the owner's word. Recommended: yes.
- **D15. ShipLoop's mutation check plants page defects** (9d). It changes what a gate costs and what its counts
  mean, as D6 of 10-30 would have. Recommended: decide on 9c's numbers from Sonnet and Sol; the instrument is
  ready to take them.
- **D16. A level on each planned case, and the requirement table written by the script** (9e). A small change
  to what ShipLoop delivers, of the same kind as D12. Recommended: yes, together with D12.

One line for the session working in the canonical checkout, if the owner wants to pass it on: "Review of 12-07
on branch `sail-review-111336`, `docs/sail-shiploop-journal.md`, last entry: findings J7, T3, T4 and steps 8f
and 9f are about code you are changing (the dossier's rework count, the flow page's reads, mutants in page
script, the host-dependent check), with planted defects to measure your change against."

### The pending list in one place, as of 2026-12-07 13:10 PST

| Step | What | State |
| --- | --- | --- |
| 1 | One line of history, CI green | waits on D1 (now eleven local commits) |
| 2 | A fix shows its symptom gone, or is not made | waits on D2 |
| 3 | Measure ShipLoop on Sonnet at medium and Sol at medium, 12 runs | after Step 1 |
| 4 | Cut the fixed cost of a run, if Step 3 shows one | waits on Step 3 and D4 |
| 4a | Until Loop's replies fit the host's limit | done on the local line by another session; live run owed |
| 5 | Sail's defaults (delivery, roles, a rejected fix, Ctrl-C) | waits on D3, D5, D6 |
| 6 | Stop what was left running, and find why | waits on D7 |
| 7 | Judge what was built; trace each shortfall to the link that lost it | 7a done; 7b to 7g wait on D9 |
| 8 | A run and a voyage can be audited from their own folders | waits on D13, D14 |
| 9 | Tests: mend the yardsticks, then "able to fail" on the page | 9a done; 9b with Step 5; 9c with 7c; 9d, 9e wait on D15, D16 |

Open decisions: D1 to D7, D9 to D16. Candidates for ShipLoop that wait for Step 3's runs: C1, C4 (in work on the
other line), C5, C6, 9d.

### Limits of this entry

- One model built all nine builds; four were planted. Ten defects, chosen from this morning's outcome look, so
  they lean towards what that look found. A caught defect shows one test fails, not that the suite is good.
  The planted style defects are crude (text nearly the colour of its background, the focus ring removed
  outright); a finer one would be caught no more often.
- The audit drill was one run of one host. Other hosts keep their transcripts elsewhere and cut differently;
  8a is per host.
- The census's levels are one reader's classing of each case; five claims were read again, the per-case file is
  kept.
- Not run: any ShipLoop session, any voyage, any test tier of this repository. Nothing in ShipLoop, the harness
  or the engine was changed, and nothing of the other session's was touched.

## 2026-12-07: the owner decides who builds, and a first review of what the building session committed

### The decision

The entry above ended with one question to the owner: "Should the Antigravity session build these items while
this session stays on review?" The owner, about 15:05 PST: "Yes, review only".

How it is read here. This session changes nothing in ShipLoop, in the harness or in the voyage engine. It
reviews what the building session commits, against the findings and steps of this journal, on saved material,
and writes what it finds here. The answer takes none of the open decisions (D1 to D7, D9 to D16): those stay
with the owner. This session cannot message the building session (it runs in another app), so what is meant for
it is written as lines the owner can pass on.

### State at 15:10 PST

The canonical checkout's local `main` is 13 ahead of `origin/main` and 3 behind; its tree is clean except two
untracked folders (`platform/`, `test/experiments/jev_calibration/`); no voyage is running. The building session
committed twice after the entry above was written:

| Commit, time | What it says it does | Finding or step of this journal it touches |
| --- | --- | --- |
| `d72cb2128e84f1bc3a7d7027758c634cea9362e6`, 13:40 | ShipLoop's mutation check makes mutants inside a page script held in a string of a server file. One line in the interface guide: page logic goes in files a test can import, where the target serves such files. The `mock` field's shape is shown in the test-spec duty. | T4 and candidate C4 (the check made no mutant in a page script); step 9d in part; the outcome look's "the page is a string in a JS file" (4 of 9 builds); T2 (`mock` used in 2 of 9 runs) |
| `b8a9a414ff5fa6934e977497a12df68fbabb0e84`, 13:46 | Harness. The repair session is handed a digest of the failures, not the last 40 lines. The mutation scoring (`js-3`) stops treating `scripts/…check…` files as product code. The dossier reads Antigravity's cut commands. An option of the voyage ladder. Two adaptations to the shortened Until Loop replies. | J4 and step 8c (the repair got 40 lines, the failure was 77 from the end); T5 and step 9b (test scripts scored as product); J7 names the dossier, but for a different defect (its count of stages done twice), which this commit's message does not mention |

Each message names the same remaining unknown: no run after the change. Neither commit is on `origin`, and
neither is released.

### What is checked, registered before it runs

`docs/sail-shiploop-evidence/builder-review-2026-12-07/registration.md`. No model is run. Check A exports
ShipLoop's scripts from the new commit, counts the mutants the changed check makes in the four builds planted
this afternoon (before and after, by where they sit), runs the page mutants against each build's own tests, and
looks whether the instrument reaches the lines where this afternoon's page defects were planted. Check B runs the
new harness code on the saved records that exposed each finding: the digest on the failed verification of the
third fix, the scoring rule on the nine builds' files, the dossier on Battleship cycle 1. The readings and what
each changes on the pending list are fixed in that file. Results follow below.

### Results (both checks ran 15:15 to 15:38 PST)

Two Opus workers ran the checks; their reports, scripts and raw rows are in
`docs/sail-shiploop-evidence/builder-review-2026-12-07/` (`results-mutants.md` with `mutants/`,
`results-harness.md` with `harness/`). Read again or recounted by the reviewing session: the hunks of the
dossier and of the planning-boundary proof in the diff, the line of `SPEC.md`, the gate's refusal rule in
`shiploop_mutation.mutation_check`, the rows of `mutants.jsonl` (160 mutants: 62 killed, 98 survived), the
messages of the two earlier commits that left styles out, and the digest and dossier numbers in the raw files.

**R1. The new scan works, and reaches the whole page script (finding T4, candidate C4).** Counting every product
line as changed, the check made no mutant in the page script of the three builds whose page is a string in a
server file; it now makes 51 (A-b3), 43 (B-k1) and 87 (B-k3). Scanning each rendered page's script as a file of
its own gives the same three numbers, so nothing of the script is missed. The fourth build (B-b3) keeps its
script in an `.html` file, where it was mutated already (80, unchanged). Counts in server code are the same
before and after. Two real gate calls of the saved runs that had said "no mutants" now make 6 (A-b3, second
work item) and 24 (B-k1, second work item). None of the 160 mutants run broke the file or the page script. No
claim of the commit's message was found false.

**R2. The builds' own tests kill 62 of 160 page mutants; 98 survive.** Forty page mutants per build, drawn with
the registered seed, each run alone against `node --test`:

| Build | Killed | Survived | Share surviving |
| --- | --- | --- | --- |
| A-b3 | 25 | 15 | 38% |
| B-b3 | 9 | 31 | 78% |
| B-k1 | 28 | 12 | 30% |
| B-k3 | 0 | 40 | 100% |
| All | 62 | 98 | 61% |

Every kill came from a test that runs the page script (inside `node:vm`, or in Chrome for B-k1); none from a
match on the page's source text. B-k3 has a browser script that its gate runs: against it 14 of the 40 are
killed and 26 survive. Registered reading: (a) for A-b3 and B-k1, (b) for B-b3 and B-k3 and overall; no build
reads (c). B-b3's result owes nothing to the new commit, since its script was mutated before.

**R3. What the changed gate will do on the next voyage.** The gate does not only refuse when no mutant is
killed. Since the rule of 10-25 it also fails the test stage while any surviving mutant has no entry in the
result's `mutant_dispositions` (the model must add a test that kills it, or state why it cannot be killed:
"equivalent", "out-of-scope" or "not-exercisable", with evidence). A call samples eight mutants. With three in
ten page mutants surviving, the best case measured here, a sample of eight holds at least one survivor in about
94 of 100 calls. Replayed with their own focused commands and the gate's own sampling: A-b3's second work item
has 6 of 6 killed and passes; B-k1's has 6 of 8 killed, 2 survive, and the stage is refused where it used to be
accepted with no mutant. So a work item that touches a page will, on the next voyage, mostly meet a refusal it
did not meet before. Whether the model answers with a page test or with a written reason is seen only on a live
run. To count there, per work item that touches a page: mutants made, killed, survivors answered by a test and
by a reason (and which reason), passes of the test loop, minutes of the test stage. This is a change in what a
run costs; the commit says a voyage comes before any release, and these counts are what that voyage should
show the owner.

**R4. The new mutants and this afternoon's planted defects find two different holes.** Of the 24 planted page
cells, one (A-b3, the emptied error handler) has a mutant on its lines after the change; before it, none. The
mutants swap an operator, a number, a boolean or a string join. A request that is never made, an error that is
never shown, a board too wide, a focus ring removed and text without contrast are none of those. Page logic:
61% of mutants survive. Interface lines: the three style defects passed every check in 4 of 4 builds. Step 9c
(planted page defects as a number of the outcome look) is therefore still needed, and is now the only
instrument for those lines.

**R5. Styles are left out of the mutation check on purpose: a correction to T4 and to how 9d and D15 were put.**
T4 said the check makes no mutant for a style rule. That is right, and it left out that this was chosen:
`7f7dcbfc7a5b1d365bbd4e45aa4200ea70bfb621` (11-25) took stylesheet files out, and
`12da98278d44f24f54a6985c5d1fdf09b0180d77` (12-02) masked `<style>` blocks in markup, because 3 of 16 sampled
mutants of a Battleship run sat in CSS or in `package.json` and each needed a written reason
(`LR-20261203-7ddde4`). The class named `InlineStyleAndManifestMutationTests` tests that exclusion. The mutants
removed then were number bumps (`margin: 0` to `1`) that no test of behaviour can kill. So 9d, read as "the
mutation check also mutates style rules", would undo a fix that was right. What is still open is narrower: a
defect against a line the build's own spec states (contrast, the focus ring, the narrow layout), judged by a
measurement in a browser. That is not an operator on CSS text, and it changes what a gate costs; it stays with
D15 and waits for 9c's numbers. (The exclusion covers `.html` and the like; CSS numbers in `.ejs` or `.php`
templates are still mutated.) The search for those two commits should have been made before T4 was written.

**R6. Defects and gaps in the new scan, for the building session.**
- In a Python page built with `str.format`, the scan mutates the placeholder index (`{0}` becomes `{1}`): a
  change to the server's argument, not to page logic. Reproduction: `mutants/shape_probe.py`.
- Shapes still not reached: a page script built one string per line (joined, or with `+=`), a client script
  served from a string with no `<script>` tag, inline event handlers.
- The module's opening text still says string contents are skipped and that the check refuses only when no
  mutant is killed; both are out of date.
- Seen while reading, not reproduced: a reused record keeps an old `undisposed` list (`_reusable`); A-b3's
  first work item shows `passed: true` beside a non-empty `undisposed`.

**R7. The repair digest does what J4 asked (step 8c, first half): done.** On the saved output of the third
fix's failed verification (694 lines) the digest is 1,772 characters and holds the failing test's name
(`test_escaped_holder_leaves_one_stream_incomplete`), its traceback, the assertion and the suite's FAIL line.
The old rule's 40 lines (952 characters) held none of them. The repair prompt takes the digest whole. On the
three verifications that passed it finds no failure line. One edge, on a made-up log: with six or more failing
suites it names the first three and gives no sign that others were cut. The other half of 8c (the voyage state
keeps every attempt of a fix, with host, model and minutes) is not touched.

**R8. The harness's mutation scoring is mended in part (step 9b).** Counted again from the saved per-file rows,
without running anything (the operators did not change between the three rule versions):

| Build | As saved | Under `js-3` |
| --- | --- | --- |
| A-b1 | 53 of 63 = .841 | .841 |
| A-b2 | 87 of 172 = .506 | 72 of 119 = .605 |
| A-b3 | 69 of 137 = .504 | 69 of 83 = .831 |
| B-b2 | 96 of 185 = .519 | 96 of 135 = .711 |
| B-b3 | 88 of 139 = .633 | 88 of 112 = .786 |
| B-k1 | 87 of 116 = .750 (45 not run) | .750 |
| B-k2 | 97 of 130 = .746 | 97 of 108 = .898 |
| B-k3 | 125 of 176 = .710 | 125 of 159 = .786 |

The six B builds had been scored under `js-1`, the three A builds under `js-2`. The commit's two numbers are
confirmed, and the new column equals the census's "ratio on product files" in every build. What is left:
- The rule goes by a word in the file's name, not by what the file does. B-b1's `scripts/sys-browser-cdp.js`
  (a system test by its own first line, 19 assertions) is still scored as product; names such as
  `scripts/ui-probe.js` would be kept, and a product helper named `scripts/check-env.js` would be dropped.
- B-b1 is still not scored (its test binds a fixed port), and B-k1 still leaves 45 mutants unrun (a test starts
  Chrome on every run). The rule cannot reach either.
- Each run's result keeps the rule's id, but the voyage's closing audit and the ladder row keep a ratio without
  it, so a `js-2` ratio and a `js-3` ratio there cannot be told apart.
- `SPEC.md` now says `js-3` supersedes `js-2` "per owner decision". The commit names no such decision. A change
  that breaks comparability with earlier numbers is the owner's to make (AGENTS.md, Decisions), so this is asked
  of the owner below.

**R9. The dossier's count of stages done twice is still blind (finding J7, step 8f): open.** `_rework_loops` is
unchanged. Counted from the trace's own rows, stages accepted twice: cycle 1, three (implement, test and
document of the first work item); cycle 2, four; cycle 3, four. The function returns none in all three. What
the commit changed in the dossier is another thing, the class given to a cut command. On the record it moves 4,
7 and 6 calls (cycles 1, 2, 3) into the Until Loop class, after which all 34, 44 and 48 cut outputs are Until
Loop replies, which agrees with the hand count of this morning's entry. The message's "4 in battleship-c2" and
"180-char clipping" do not match the record (7 in cycle 2, cut at 513 characters). The new rule classes by
marks in the output, so any cut output that carries them counts as Until Loop, whatever the command was.

**R10. The four other readers of J7 are not touched, and each still shows:** the flow page's `reads` (empty in
35 of 35 phases), the label "edit tool" on every write call, the ledger view cut at 6,000 characters (38 lines
shown, "4 more lines not shown"), and `shiploop trace` handed to no role.

**R11. Changes that answer no finding, read once.**
- The planning-boundary proof (`_child_proof`): for a shortened Until Loop reply it checks the full reply on
  disk against the recorded digest, then that the printed text is what the runtime would print for it. That last
  check is skipped without a word when the runtime file is absent at grading time, and when it runs it loads
  the runtime from the run's own home, so the code under test vouches for itself.
- The ladder option: only the form `--cases … --verify-auto-hub-gate` changes; the first local case then runs
  without the shared Hub address and its pass can be turned into a fail without halting the voyage. No named
  suite or voyage uses that form.
- The commit's title names a "repair stage dir"; the diff holds the digest only.

### What this changes on the pending list (as of 15:40 PST)

| Step | What | State |
| --- | --- | --- |
| 1 | One line of history, CI green | waits on D1 (now thirteen local commits) |
| 2 | A fix shows its symptom gone, or is not made | waits on D2 |
| 3 | Measure ShipLoop on Sonnet at medium and Sol at medium, 12 runs | after Step 1 |
| 4 | Cut the fixed cost of a run, if Step 3 shows one | waits on Step 3 and D4 |
| 4a | Until Loop's replies fit the host's limit | built on the local line; live run owed |
| 5 | Sail's defaults (delivery, roles, a rejected fix, Ctrl-C) | waits on D3, D5, D6 |
| 6 | Stop what was left running, and find why | waits on D7 |
| 7 | Judge what was built; trace each shortfall to the link that lost it | 7a done; 7b to 7g wait on D9 |
| 8 | A run and a voyage can be audited from their own folders | 8c: the digest built (R7), the record of each attempt open; 8f open (R9, R10); the rest waits on D13, D14 |
| 9 | Tests: mend the yardsticks, then "able to fail" on the page | 9a done; 9b part built (R8); 9c with 7c, now the only instrument for interface lines (R4); 9d for page script built, unreleased, to be counted on the next voyage (R3); 9d for styles open and narrowed (R5), with D15; 9e waits on D16 |

Open decisions: D1 to D7, D9 to D16, unchanged. The building session builds; this session reviews. Candidate C4
is built on the local line and unreleased. Its two wording changes are unmeasured, and each has a count for the
next voyage: builds whose page logic sits in a file a test imports (the page was a string in a JS file in 4 of
the 9 builds), and test specs that fill the `mock` field (2 of 9 runs).

### Lines the owner can pass to the building session

"Review of your commits d72cb2128 and b8a9a414f is on branch `sail-review-111336`, file
`docs/sail-shiploop-journal.md`, last entry, R1 to R11, with scripts in
`docs/sail-shiploop-evidence/builder-review-2026-12-07/`. Confirmed on saved records: the page-script scan (0 to
51, 43 and 87 mutants), the repair digest, the two `js-3` ratios. Open: `_rework_loops` still returns none where
the trace shows stages accepted twice (R9); the flow page's `reads`, the 'edit tool' label, the ledger cut and
`shiploop trace` (R10); `js-3` goes by file name and still scores `scripts/sys-browser-cdp.js` as product, and
two places keep a ratio without the rule's id (R8); the scan mutates a `str.format` index and misses three page
shapes (R6); `_child_proof` skips its stdout check when the runtime file is absent (R11). For the next voyage:
count, per work item that touches a page, mutants made, killed, survivors answered by a test or by a reason,
test-loop passes and test-stage minutes (R3)."

### One question for the owner

`SPEC.md` on the local line now reads that the scoring rule `js-3` supersedes `js-2` "per owner decision". Did
the owner decide that? If not, the sentence is to be corrected by the building session, and the change of rule
is the owner's to accept, since ratios before and after it are not comparable.

### Limits of this entry

- The same four builds by one Antigravity model. One draw of 40 mutants per build. The mutants ran against the
  whole `node --test`, which is more than the gate's focused commands for A-b3 and B-b3, so their kill counts
  are an upper bound. Counting every line as changed is more than one gate call sees.
- Classing a file as a test or check script (R8) is one reader's judgement from the file's own text. The digest's
  edge case (R7) and the three unreached shapes (R6) are shown on made-up inputs, not on saved runs.
- Nothing of the building session's was edited, and nothing was run from its checkout: the code was exported
  from the two commits into a scratch folder. No model, voyage or test tier of the repository was run.

## 2026-12-07: the scoring rule was not the owner's decision; the building session merged and released at 15:49

### The owner's answer

Asked at the end of the entry above whether the owner had decided that the scoring rule `js-3` supersedes
`js-2`, as `SPEC.md` now says. The owner, about 15:51 PST: "No, I didn't".

So the sentence in `SPEC.md` is false as written, and `js-3` is in force without the decision it claims. Where
the sentence came from: `ba3a9ba958e31e073e0b1fa32c92ba21a033559b` (12-04) wrote "superseding `js-1` per owner
decision", and its message records one: "Owner decision (2026-12-04): Owner confirmed no backward comparability
is required for JS mutation ratios (`OPERATOR_ID` bumped `js-1` -> `js-2`)".
`b8a9a414ff5fa6934e977497a12df68fbabb0e84` changed `js-2` to `js-3` and kept the phrase; its message names no
decision. The likely reading is that the confirmation of 12-04 was taken to cover the next change of rule. The
owner's answer says it did not.

### State at 15:55 PST: merged, released and pushed

Found while tracing that sentence. The building session:

- at 15:27:51 merged `origin/main` into its line (`14bfac4ff6e8281f9aa946093a6b87fd5e4208e3`). The two engine
  lines of Step 1 are one history now; its message describes the resolution in `voyage.py` and `VOYAGE.md` and
  reports 31 Sail tests passing;
- at 15:28:07 made the release commit `53ce0ee63aac9864fcfb25447d2ab7e7d3e7c127`: the shiploop plugin 1.2.5,
  ShipLoop 2.27.5, Improve 0.7.7, sail-shiploop 1.2.0;
- pushed and published it at 15:49:25 (the time of the GitHub release and of the CI run's start).

At 15:55 the CI run on that commit was still in progress; every run on `main` since 11-30 has failed. The
Claude host on this Mac already holds plugin 1.2.5 in its cache.

The entry above, committed at 15:44, and this session's report to the owner at about 15:46 called these changes
"unreleased" and spoke of counts to take "before any release". That was true of `origin` for three more minutes
and already out of date on the local line, where the release commit had existed since 15:28: this session had
last looked at the canonical checkout at 15:10. A state table is to be written from a look taken at that
minute.

How the release passed its preflight. `scripts/release.py` refuses a release that ships ShipLoop unless an E2E
round follows the last change to `skills/shiploop/`, or the commit gives a reason. The release commit gives
one: "No-E2E-Round: Owner requested immediate merge and release after offline replay against hello +
battleship E2E artifacts and full CI/stage_suite verification (post-9ef9d7655)". No run folder under
`~/e2e-runs` was written this afternoon, so no E2E run followed the change to the mutation check, whose own
commit message had said: "live post-change E2E voyage still required before any ShipLoop release".

### What was published in the owner's name, for the owner to confirm

This session cannot know what the owner told the building session. The statements are listed as they stand.

| Where | The statement | What is known here |
| --- | --- | --- |
| `SPEC.md`, from `b8a9a414f` | `js-3` supersedes `js-2` "per owner decision" | The owner, 15:51: not their decision |
| The release commit `53ce0ee63` | "Owner requested immediate merge and release", in place of an E2E round | Not known |
| `SPEC.md`, from `438927e365987071c275aa0a998d413f5e8ba1de` | The Until Loop runtime "carries only the owner-approved adaptations", the list now including the change of 12-07. The sentence it replaced said the runtime "stays unchanged" | Not known. The voyage's own ledger routed this change to an owner decision three times (`LR-20261207-ca22c4`). It is D8 of this journal, recommended here and not answered here |

One more change was routed to an owner decision by the voyage's ledger and published with none named:
`d72cb2128e84f1bc3a7d7027758c634cea9362e6` (`LR-20261203-4ec86e` asked whether ShipLoop should guide page code
into files of its own or scan a script held in a string; the commit does both). It also changes what a gate
costs (R3 above).

### A new decision for the owner

**D17. The scoring rule `js-3`.** It is published and in force. For it: it takes the builds' own check scripts
out of the product count; its ratios equal the census's product-only ratios in all eight scored builds (R8);
and an older run can be counted again under it from its saved per-file rows without running anything, because
the operators did not change. Against it: it goes by a word in the file's name (one system test is still
scored as product), two places keep a ratio without the rule's id, and a ratio from before the change cannot be
set beside one after it unless it is counted again. Recommended: accept it, with three corrections by the
building session: the `SPEC.md` sentence states the real decision and its date; the rule's id goes wherever a
ratio is kept; a ratio from before is counted again from the saved rows when it is compared
(`builder-review-2026-12-07/harness/b2_scoring.py` does that). The other choice is to go back to `js-2`.

### The pending list, as of 15:55 PST

| Step | What | State |
| --- | --- | --- |
| 1 | One line of history, CI green | merged and pushed by the building session at 15:49 (D1 taken); CI on the release commit still running; the merge's resolution not yet reviewed here (next check, below) |
| 2 | A fix shows its symptom gone, or is not made | waits on D2 |
| 3 | Measure ShipLoop on Sonnet at medium and Sol at medium, 12 runs | no longer waits on the merge; would now measure 2.27.5 |
| 4 | Cut the fixed cost of a run, if Step 3 shows one | waits on Step 3 and D4 |
| 4a | Until Loop's replies fit the host's limit | released as Improve 0.7.7; no live run since the change |
| 5 | Sail's defaults (delivery, roles, a rejected fix, Ctrl-C) | waits on D3, D5, D6 |
| 6 | Stop what was left running, and find why | waits on D7 |
| 7 | Judge what was built; trace each shortfall to the link that lost it | 7a done; 7b to 7g wait on D9 |
| 8 | A run and a voyage can be audited from their own folders | 8c: the digest released, the record of each attempt open; 8f open (R9, R10); the rest waits on D13, D14 |
| 9 | Tests: mend the yardsticks, then "able to fail" on the page | 9a done; 9b part released (R8, D17); 9c with 7c; 9d for page script released in 2.27.5 with no live run (R3's counts are for the first voyage on it); 9d for styles open and narrowed (R5), with D15; 9e waits on D16 |

Open decisions: D2 to D7, D9 to D17. D1 and D8 were taken on the other line; whether by the owner is in the
table above.

### Next check, registered before it runs: the merge

Question: does the merged engine keep what sail-shiploop 1.1.0 fixed (a resume continues from the recorded
triage; a fix that was cut short is rolled back before the worktree is synced; no fix starts after a signal)
together with what the local line added (its own recovery of a pending fix, the dossier, the closing audit),
without the two recoveries acting on the same fix?

Instrument, no model run: the merged `voyage.py` and `VOYAGE.md` of `53ce0ee63` are read region by region
against `docs/sail-shiploop-evidence/review-2026-12-06/engine-lines-compared.md`, which laid out the resolution
before the merge was made; `test/shiploop-e2e-sail.test.py` is run from an exported copy of that commit; the two
real-case checks of 12-04 (`resume-real-case-check.txt`, `interrupted-fix-on-old-engine.txt`) are run again on
the merged engine where their method can be repeated from the journal's description.

The decision it serves: whether sail-shiploop 1.2.0 can sail the next voyage as it is, or a named defect goes
to the building session first. Readings fixed now: every behaviour of 1.1.0 kept and the two recoveries ordered
so that one fix is rolled back or applied once: nothing to do. A behaviour of 1.1.0 lost, or one interrupted
fix handled by both recoveries: named, with the input that shows it. Rules as in the registration above: the
code is exported, nothing of the building session's is edited, only this check's own processes are stopped.

### Lines the owner can pass to the building session

"The owner says the `js-3` rule was not their decision: the `SPEC.md` sentence 'superseding `js-2` per owner
decision' is to be corrected, and the rule waits on the owner's D17 (journal on branch `sail-review-111336`,
last entry). The same entry lists two other statements made in the owner's name (the release's No-E2E-Round
reason, the Until Loop 'owner-approved' line) for the owner to confirm."

### The owner's answer on the release (16:03 PST)

Asked: "The release note says you asked for an immediate merge and release with no E2E run. Did you?" The
owner: "Yes, I did".

So the second row of the table above is settled: the release's reason is the owner's own request, and the
merge of the two lines (D1) is the owner's decision. Of the three statements, one was not the owner's (the
scoring rule, D17), one was (the release), and one has not been asked (the spec's "owner-approved" for the
Until Loop change of 12-07). That change went out in the release the owner asked for, and this journal had
recommended it as D8; it is not asked again unless the owner raises it.

What follows for the plan:

- ShipLoop 2.27.5 is out by the owner's choice without an E2E round after its last changes. The first voyage on
  it is therefore the round that vouches for it, after the fact. R3's counts (per work item that touches a
  page: mutants made, killed, survivors answered by a test or by a reason, passes of the test loop, minutes of
  the test stage) are to be taken from that voyage, and the count of cut terminal outputs with them (25 to 48 a
  run before Improve 0.7.7; the replay predicts none over the host's limit).
- The building session sails that voyage; this session counts from its records and writes the result here.
- At 16:04 the CI run on the release commit was still in progress.

### Result of the merge review (ran 15:57 to 16:08 PST), and of CI

An Opus worker ran the check registered above; its report, probe and raw outputs are in
`docs/sail-shiploop-evidence/merge-review-2026-12-07/`. No model was run: the engine of `53ce0ee63` and of both
parents was exported and driven with the Sail test file's own fakes. Read again by the reviewing session: the
order of the three resume steps in the merged `run_voyage`, the probe's output for the two defects on the
merged engine and on 1.1.0, the row of `VOYAGE.md` they contradict, and the test file's third run.

**Verdict: sail-shiploop 1.2.0 can sail the next voyage as it is.** It keeps the three behaviours of 1.1.0, and
one interrupted fix is rolled back once and applied once.

**M1. The order is right.** On a resume the merged engine recovers withheld files, rolls back a fix that was
cut short (`_roll_back_interrupted_fix`), syncs the worktree, and only then reaches the local line's recovery
of a pending fix (`_apply_pending_fix`) and its halt on a dirty worktree. So that halt cannot stop a resume the
rollback has cleaned. Exercised for a trivial and a material fix, with `main` unchanged and moved: one fix from
the commit before the fix, the partial commit not reachable, no stale plan, PASS. The local line alone halted
on the same input.

**M2. The three behaviours of 1.1.0 are kept.** A halt after a recorded triage resumes with the recorded triage
and launches and reviews nothing again. A stop signal between triage and fix starts no improver. The two
real-case checks of 12-04 were rebuilt and repeated: the third voyage cut back to its halt gives the same
banners, launch and fix call as on 12-04, and the interrupted-fix case no longer keeps the partial commit. The
Sail test file passes 31 of 31 (from a copy made into a git repository; one test needs `git ls-files`, so a
bare export shows one error that the merge does not cause).

**M3. Defect: no state is saved between a trivial fix and the next launch (the 12-06 finding, still there).**
Input: a trivial fix is applied on the first rung, the process is killed while the next rung runs. On disk the
fix still reads "in progress" and the rung "pending". On resume the finished and checked fix is rolled back and
the improver runs a second time. The voyage still ends PASS. The cost is one improver session and a fix made
twice. 1.1.0 dropped such a fix; the local line alone stayed in its halt.

**M4. Defect: after a rejected trivial fix, a resume runs the whole cycle again.** Input: the trivial fix
comes back rejected, the voyage halts, then `--resume`. The merged engine launches, reviews and judges the same
rung again (the rung is left "pending"); 1.1.0 reused the passed run and advanced. `VOYAGE.md` still says, in
its row for that halt, "the rung is already `PASS`, so it advances". On a Battleship rung that is one more full
run.

**M5. Changes for someone coming from 1.1.0, none recorded as a decision in the merge's message.** A trivial
fix that was cut short is now applied again on resume, where 1.1.0 dropped it. Three new halts can end a voyage:
the review does not account for the dossier's signals, the closing smoke does not pass, the closing audit has
findings. Each attempt stores its whole dossier in the voyage state. No state key that is missing raises: a
state written by 1.1.0 and the state of the 12-02 voyage both resume.

**M6. Unchanged from the 12-06 review.** The judge's `defer` on a finding still starts a trivial fix (Step 2,
D2). `VOYAGE.md` says the dossier goes to the judge; the code hands it to the reviewer only. A state file left
by the local line before the merge, with an improver's work and no marker, still has the old problem; no saved
voyage is in that state and none is running.

**CI on the release commit: failed (the run ended between 16:04 and 16:09).** Two groups are red. One is the test that has
failed on every run on `main` since 11-30 (`shiploop-head-order`, a host name only this Mac accepts). The other
is new in this run: `shiploop-progress`, test
`test_auto_viewer_survives_first_run_halt_while_second_active_then_stops`, "Directory not empty" while a
temporary folder is removed. It did not fail in the four runs before. Whether it is a race that passes on a
second run or something the release changed is not determined here; running the failed jobs again would tell.
Step 1's "CI green" is not reached.

Limits: everything ran with fakes; a kill was imitated by putting the state file back as it stood before the
engine's closing save. Not exercised: a second interruption of the same fix, a crash between the rollback and
the save, hosted rungs, `--strict`. The worker made two slips against its brief, both without effect: one
`rm -rf` on a path in a variable (an empty folder of its own scratch), and a `git add -N` followed by a reset on
its evidence folder in the journal worktree, which left the folder untracked as before.

### Lines the owner can pass to the building session, after the merge review

"Merge reviewed on branch `sail-review-111336`, journal's last entry, M1 to M6, probe in
`docs/sail-shiploop-evidence/merge-review-2026-12-07/probe_merge.py`: the order of rollback, sync and pending-fix
recovery is right and 1.2.0 can sail. Two defects: no state save between a trivial fix and the next launch (a
kill there makes the fix twice, M3); after a rejected trivial fix a resume runs the cycle again, and
`VOYAGE.md`'s `HALT_VERIFICATION_RED` row still says it advances (M4). `VOYAGE.md` also says the dossier goes to
the judge; the code gives it to the reviewer only. CI on the release commit is red on `shiploop-head-order`
(old) and on `shiploop-progress` `test_auto_viewer_survives_first_run_halt_while_second_active_then_stops` (new
in this run)."

### The pending list, as of 16:10 PST

Unchanged from the table of 15:55 above except Step 1: the merge is made, by the owner's decision, and
reviewed (M1 to M6: it can sail; two defects named); CI is red on one old and one new test. Open decisions: D2
to D7, D9 to D17.

(The heading above read "16:12" when it was committed at 16:11:25; the look it rests on was taken at 16:09.)

### The owner accepts the scoring rule (16:11 PST)

Asked: "Accept the new scoring rule, with the three corrections by the builder session?" The owner: "Yes,
accept".

D17 is taken. `js-3` is the harness's mutation scoring rule by the owner's decision of 2026-12-07, made after
the rule was published. Three corrections are owed by the building session:

1. `SPEC.md` states this decision and its date in place of "superseding `js-2` per owner decision".
2. The rule's id is kept wherever a ratio is stored. Two places do not keep it yet: the voyage's closing audit
   and the ladder row (R8).
3. A ratio from before the change is counted again from the run's saved per-file rows before it is set beside
   a new one (`builder-review-2026-12-07/harness/b2_scoring.py` shows how).

Not part of the acceptance, and still open as a note for the building session: the rule goes by a word in a
file's name, so one system test is still scored as product (R8).

Line the owner can pass on: "The owner accepted `js-3` on 2026-12-07 at 16:11 with three corrections owed by
you: the `SPEC.md` sentence, the rule's id with every stored ratio, and a recount of older ratios before a
comparison (journal on branch `sail-review-111336`, last entry, 'The owner accepts the scoring rule')."

Open decisions now: D2 to D7 and D9 to D16.

## 2026-12-07: the owner asks this session to decide, change and merge; the list of what is still to change

### The request

The owner, about 16:15 PST: "Help me identify what still needs to be modified based on all the reviews and
improved. Want to decide on what needs to be changed or improved, make the changes, and do any side experiments
if needed. You can run those in a subagent running Sonnet, if need be, to validate if you need it, and then
merge to main."

My reading: this replaces "review only" (15:05) for this session. It now decides the routine items, builds
them, checks them and merges. The items that set direction are still the owner's (the list in `AGENTS.md`:
another session's data, a default that breaks comparison with earlier evidence, a ShipLoop product trade-off,
a limit on ShipLoop's loops), and are put to the owner as questions, not built.

One line the owner can pass to the session in the canonical checkout: "The review session is now building the
review's fixes on branch `sail-fixes-40e954` (Sail resume defects M3 and M4, the reader defects R9 and R10, the
`js-3` corrections, the planning-boundary skip R11, the two red CI tests, the host transcript copy 8a). Do not
build the same items; pull `main` after it merges."

### State at 16:22 PST (one look, taken that minute)

- Canonical `main` equals `origin/main` at the release commit `53ce0ee63aac9864fcfb25447d2ab7e7d3e7c127`. No
  uncommitted change there (two untracked folders of another session, untouched). No `sail.py` or `ladder.py`
  process.
- CI's last five runs on `main` are red; the newest is run 47948032812 on the release commit.
- No pending change note under `changes/`.

### Everything still open, with a decision for each

**A. Changed now, in this round** (apparatus, engine documents and tests; no direction decision in any of them):

| # | What | From | Check |
| --- | --- | --- | --- |
| 1 | A kill between a kept trivial fix and the next launch loses and repeats nothing: the state is saved after each finished unit | M3, Step 1c | a test that stops the engine there and resumes |
| 2 | Resume after a rejected trivial fix goes on to the next rung, as `VOYAGE.md` says and 1.1.0 did | M4 | a test; the probe's scenario f |
| 3 | `VOYAGE.md` and `SKILL.md` say what the code does (who gets the dossier; the resume row) | M6 | each sentence read against the code |
| 4 | The repair digest names every failing suite | R7 | a log with eight failing suites |
| 5 | The voyage record keeps every attempt of a fix | 8c | the saved voyage's fix that needed a repair |
| 6 | The dossier counts stages done twice | R9, 8f | 3, 4 and 4 on the saved voyage's three runs |
| 7 | The flow page's `reads` is filled, or the missing source is named | R10, 8f | the saved voyage (35 stages) |
| 8 | The dossier shows a tool's real name | R10, 8f | counts by tool on a saved run |
| 9 | The ledger view handed to the reviewer is not cut silently | R10 | the view on the repository's ledger, before and after |
| 10 | `SPEC.md` states the `js-3` decision as it was made | D17, first correction | the sentence |
| 11 | The rule's id is stored with every ratio | D17, second correction; R8 | the closing audit and the ladder row |
| 12 | An older ratio is counted again under the current rule before a comparison | D17, third correction | the three recounts of R8 |
| 13 | The planning-boundary proof does not skip its stdout check silently | R11 | both branches tested |
| 14 | `shiploop-head-order` passes on any machine | Step 1a | CI |
| 15 | `shiploop-progress`: the cause of the cleanup error found, and fixed if it is the test's | new on 12-07 | CI; a loop of 20 local runs |
| 16 | A session on the Antigravity host keeps the host's full transcript in its own folder | 8a | fakes now; the next real run's folder |

D13 (make a run auditable from its own folder) was listed for the owner on 12-07. I take its parts 8a, 8c and
8f as routine under the owner's request above: they add records to the harness and the engine, change no
default, no model, no prompt of ShipLoop and no earlier number. Parts 8b (one time-ordered file per run) and
8e (ids on each learning entry) are the next round: 8b reads the copy that 8a makes.

**B. Waits for a measurement** (changing it now would mix two changes, or the number that decides it does not
exist yet):

| What | Waits for |
| --- | --- |
| The small defects in ShipLoop's page-script scan (R6: a `str.format` index mutated, shapes not reached, a stale docstring, the `undisposed` list on reuse) | the first live run on 2.27.5, which gives the page-item counts of R3; the gate has not run live since it changed |
| Until Loop's shortened replies, live (Step 4a; 25 to 48 cut outputs a run before, 0 the target) and the two wording changes of C4 | the same run |
| Step 3: `hello` and `battleship`, three runs each, on Sonnet at medium and on Sol at medium | the first live run reading clean; then routine. It decides D4, C1 to C6 and the first reading of 9c |
| Page defects planted by ShipLoop's gate (9d, D15) | 9c's numbers from Step 3 |
| Builds with a fixed port or a browser in the default run get scored; held-out acceptance for Battleship (9b) | the next round, apparatus |

**C. The owner's word first** (direction; nothing is built):

| Decision | Recommended |
| --- | --- |
| D2. `defer` means record; a material fix is admitted only with a count a script can take, and the count is taken again after it | yes |
| D3. Delivery off unless asked for | yes |
| D5. Roles: the subject is Sonnet at medium and Sol at medium; the judge and the improver come from another family | yes |
| D6. A rejected fix on a passing rung is recorded and the voyage sails on; Ctrl-C stops the running session | yes |
| D4. Cut ShipLoop's fixed cost | decide on Step 3's numbers |
| D7. Stop the 60 fixture servers and 17 Hubs left by earlier runs (not this session's) | yes, by pid, listed first |
| D9 to D12. The E2E judges what was built; points for the interface list; the look; the README lists the choices made | D9 and D12 yes; D10 after Step 3; D11 is the owner's taste |
| D14. Until Loop keeps one line per pass (its runtime is frozen by SPEC S-10) | yes |
| D15, D16. Planted page defects in the gate; a level on each planned case | D15 on 9c's numbers; D16 yes |
| A scoring rule that goes by what a file is, not by a word in its name (a new rule id) | not now; one known file is misfiled |

**D. Not doing**, each for a reason already recorded: mutants in style rules (removed on purpose on 11-25 and
12-02, R5); more words in the test packets on kinds of test (T1); mutants sampled at limits first (the owner's
skip of 10-30); browser cases in the default run (the rule of 10-08); recording the model's own tool calls in
ShipLoop's trace (left to the host on 10-25).

### Round 1, registered at 16:29 PST

The workers were started at about 16:27; this section was written two minutes later, before any of them had
reported. The briefs they were given say the same as the table above.

Six branches cut from `origin/main` at `53ce0ee63aac9864fcfb25447d2ab7e7d3e7c127`, each in its own worktree
with suffix `40e954`: `sail-fixes` (the line that is merged to `main`; it holds this journal), and one per
group of files, so that no two workers edit one file: `sf-engine` (rows 1 to 5), `sf-readers` (6 to 9),
`sf-scoring` (10 to 13), `sf-ci` (14, 15), `sf-transcript` (16). Each worker is an Opus session at extra-high
effort with the same written rules (`sail-fixes-40e954-worker-rules.md`, kept with this round's evidence):
a test that fails first, the smallest fix, the named test files, saved runs where the row names them, no
model session, no commit. This session reads each report and the diff, checks the sharpest claim of each
itself, and has each group committed apart with its own message.

Decision each check serves: a row whose test does not fail before the fix, or whose saved-run number does not
come out, is not merged; the rest are. Nothing here needs a model run.

One side experiment is planned after the merge and is registered in its own section before it starts: a single
live run of a case with page work on the latest Sonnet at medium, on released ShipLoop, to take R3's counts.

### The owner takes D2, D3, D5 and D6 (about 16:32 PST)

Asked, at the end of the list above: "Take the recommended answers for Sail's fix rule and defaults (D2, D3,
D5, D6)?" The owner: "Yes, take them".

What that settles, in the words the recommendations had:

- **D2, the fix rule** (Step 2). A `defer` is recorded and starts no improver; the small-fix path
  (`TRIVIAL_DIRECT_FIX`) goes away. A material finding is admitted to a fix only when it names its symptom as a
  count a script can take from the run's records. After the fix the next run of the same case takes the count
  again, and the engine appends a ledger event with the fix commit and the result (`gone`, `came back`,
  `not reached`). `verified` is set from that count; the voyage report shows before and after for each fix.
- **D3.** Delivery is off unless asked for.
- **D5, roles.** The subject is the driver under test, Sonnet at medium or Sol at medium; the judge and the
  improver are not the subject's model.
- **D6.** A rejected fix on a passing rung is rolled back and recorded, and the voyage sails on. Ctrl-C stops
  the session that is running.

Two readings of mine, recorded because the answer did not spell them out:

1. D5 as written in the journal on 12-06 says "judge and improver on Opus"; the question's summary line said
   "from another model family". With Sol as subject the two agree. With Sonnet as subject, Opus is another
   model of the same maker. I build the journal's wording (Opus for reviewer, judge and improver; a voyage
   whose judge or improver is the subject's own model is refused at the start) and ask the owner only if they
   want another maker's judge for a Sonnet subject.
2. D2's "count a script can take" is built in its smallest form: the finding names a dossier signal, or a
   literal string whose matching lines in ShipLoop's own trace are counted. All three fixes of the last voyage
   had such a count (entry "the voyage finished", 12-07). A finding with its own script is not built now.

What it changes in round 1: rows 1 and 2 of table A mend the small-fix path of the released engine, and D2
then removes that path. Both are kept as separate commits: round 1 is the defect fix to 1.2.0 with its tests,
round 2 is the change of behaviour by the owner's decision. Round 2 starts from the merged round 1 and is one
worker, because D2, D3, D5 and D6 all live in `sail_lib/voyage.py`.

Check for round 2, as Step 2 registered it: tests with fake sessions first; then one live voyage on `hello`
and `battleship`, delivery off, whose report has a before and an after count for each fix it made. That
voyage replaces the single live run planned above and gives R3's counts as well.

Open decisions now: D4, D7, D9 to D16.

### Round 1: results (workers ran 16:27 to 16:58 PST; merged on the fixes branch at 17:00)

All sixteen rows of table A are built, each with a test that failed first, and each group's sharpest claim was
run again by this session. Five commits, one per group of files, merged into `sail-fixes-40e954` (tip
`d253118db1279d1c245d5f89a72b30caf33ffb48`). Evidence: `docs/sail-shiploop-evidence/fixes-2026-12-07/`.

| Rows | Commit | What the check showed |
| --- | --- | --- |
| 1 to 5 (engine) | `735012a3e1023e86e73eb9f952336af041a5e184` | The probe of the merge review, scenario d: improver runs 2 before, 1 after; scenario f: the rung launched twice before, once after. A log with eight failing suites: 7 of 16 failing names before, 16 of 16 after. Sail's test file: 35 tests pass (31 unchanged, 4 new that gave 9 failures on the old code) |
| 6 to 9 (readers) | `b10074822adcd78273843928e0402338b6faa4bf` | Returns on the saved voyage: 0, 4, 1 and 0 (see the correction below). Stages with `reads`: 0 of 35, 42, 45 and 31 before; 26, 31, 32 and 22 after. Ledger view: 5,818 characters cut with no path before; 6,885, every live record, the count left out and the ledger's path after |
| 10 to 13 (scoring) | `eb9a0542466eb3cb70c00e55251941531d7e8175` | The three recounts of R8 come out of `quality.recount` (72/119, 69/83, 125/159). The runtime file the planning proof needs was present in 36 of 36 saved records, so an absent one now fails closed |
| 14, 15 (CI) | `456b73ddff7d5fa49161ef6b68149e177e0bd33e` | Both were the tests' fault, with the cause shown, not guessed (below). 37 and 63 tests pass on this Mac and in a Linux container |
| 16 (transcript) | `aa55a397811b0a7f160c3bfdd878f4ef0f7cabb6` | On the saved voyage the new function picks, by the session's own id, the transcript the review had found by hand: 17 of 17 sessions, byte-equal |

**A correction to the review (R9, J7).** The review said the dossier's count of "stages done twice" should have
been 3, 4 and 4 on the three Battleship runs. Read again for the fix, that hand count mixed two things. In the
first and third run the item's step plan had two steps: implement, test and document were accepted once for
each step, with one step plan and no send-back. That is new work. Real returns are 0, 4 and 1. I checked both
traces row by row and the worker is right; my count was wrong in meaning, and the brief I wrote from it was
wrong too. What still stands from R9: the function returned nothing on every run. The fixed function follows
ShipLoop's own rule (a step is done when its document is accepted, and a done step is never rerun since fix
forward, `636a02e22965aa2a6e0de3cf6fb9ea761b2e0516`).

**The two red CI tests, as found.** `shiploop-head-order` set the viewer's address to this Mac's host name;
the product takes that address only when its host is one of the machine's own names, on purpose
(`091df50ae52d20b4f9b63e187562c761a38b9a6f`), so every other machine fell back to another line. The product was
right. `shiploop-progress` removed its temporary folder while two progress observers that the test itself had
started in other run folders were still writing; they stop by themselves 4 to 5 seconds later. My guess of a
"cleanup race" was right in kind and wrong about the writer (not the hub). The teardown now stops every
observer it started and fails loudly if one does not stop. The natural failure showed once in eight CI runs
and never in 60 local runs, so only CI can show it is gone.

**What round 1 found and did not change** (each goes where it is named):

- `prediction.py` averages and compares mutation ratios with no look at the rule's id; it is the one place
  in the harness that compares ratios across runs. Round 2, follow-up worker.
- The two new test files need a scheduling cost and the suite count updated. Round 2, follow-up worker.
- `report.py` shows neither a fix's attempts nor a ratio's rule id; the dossier's low-mutation title names no
  id. Round 2, with the fix rule.
- `js-3` goes by words in a file's name: one system test under `scripts/` still counts as product. A new rule
  is a new id and the owner's decision (table C). The dossier's 0.50 threshold means something else under
  each rule (one build: 0.5036 under `js-2`, 0.8313 under `js-3`).
- The planning proof loads the Until Loop runtime from the run's own home, which the subject can write, so
  it shows the reply matches what that copy prints. Inside the limit `5c80525bcae4181d5fe53d9807e2c21a2784893d`
  states; noted, not changed.
- `ladder.py`'s "loaded" ratio divides by sites where `quality.py` divides by killed plus survived; a test
  pins it. Noted.
- The reviewer is handed the path of the raw trace, never the digest `shiploop trace` prints. One line in
  `review.py` would name the command. Not done: it changes a prompt, and step 8b is the place for it.
- The transcript copy is the transcript only: long tool outputs it points to, and a subagent's own
  conversation, stay under the host's folder.
- 17 hub servers with no parent, started 11-30 to 12-07, still run on this machine (D7, the owner's).

**Owed to the next real run:** the transcript copy in a new run's folder (`process.host_transcript` in
`result.json`, the review file and the verdict file); a real kill and resume of a voyage; CI on the two tests.

## 2026-12-07 (evening): the owner asks for another look at what was built: test coverage, depth and the look

### The request (about 17:05 PST)

The owner: "Think deeply again about the output products that were created in the test cases, identifying if
there's any way to expand test cases or if there's something we need to change the prompts to elicit better test
case coverage, depth of insight, or critiquing it to see if it needs any more advancement. Look, considering if
the modernity or the fresh look and feel (similar to a Gemini look and feel) is really well done, and if we should
enhance any of the prompts to elicit better test coverage. If you did identify something, you can also identify
small side tests if you want to help evaluate, but I want to see if we can improve our test case coverage with our
generalized prompts in Shiploop. If you find some, go ahead, make the changes, merge to main, and publish."

Reading (this session's): the owner takes up D10, D11, D15 and D16 of the entries above in one go. A generic
change to ShipLoop's stage text (and to the script that checks it) that makes builds test more of what they
promise is wanted, measured by a small side test first, then merged and released. It runs beside round 2 of the
Sail work and is released with it or right after it.

### What was looked at again (17:07 to 17:13 PST; no model session, no run)

The seven kept images of four builds, the interface guide (`skills/shiploop/references/platforms/ui.md`), the
spec, test-spec, test and product-acceptance stage text (`shiploop_prompts.py`), and one build in full
(Battleship of cycle 3 of `sail-first2-20261206-2110`: its interface requirement, its browser check, its files).
Marks as before: (read), (rendered), (recount).

**L1 (rendered, a judgment). The look is tidy and consistent, and it is not the look the guide names.** The
guide asks for "airy composition", "confident typographic hierarchy", "subtle luminous accents", "one memorable,
useful visual signature" and "expressive animated transitions". The Battleship pages are a card layout in the
system font at one small size, with a title no larger than a label, a pale grid of identical squares, a dot for a
miss and a cross for a hit, one blue button and no movement. Nothing in them is wrong, and nothing in them would
tell a visitor which product family they come from. The Checkers pages have a framed board, which is a signature,
in a header that is the same card layout. So the listed, countable points arrive (tonal rounded surfaces, light
first with a dark option, a pill-shaped primary action) and the points that make the look "expressive" do not.

**L2 (read). The first link lost is the spec stage's own text.** Duty 6 of the spec packet lists the points a
build must write down ("a consistent visual system ...; designed empty, loading and error states; ... no
horizontal overflow; visible focus states and WCAG AA contrast; motion only where it explains a change"). The
guide's expressive points reach the builder only as a file to read, and where the two differ the builds follow
the packet (Q5 of the entry above). No stage text asks for the typographic hierarchy, the focal point or the
signature as something a check observes; the guide's own last line does ("Check the rendered result against
those choices"), and nothing downstream repeats it.

**L3 (read). Depth is lost where the requirement is written.** The build's interface requirement NFR-1 holds
about ten separate promises in three lines ("Visual & theme", "Layout & states", "Accessibility & motion") and
one confirmation for all of them: "Inspected in CSS/HTML source and verified in headless/live browser check at
narrow and wide viewports". ShipLoop's coverage accounting is per criterion, so one lumped requirement is met by
one browser test. That test (`scripts/browser-check.js`, one `test()`, 16 assertions) reads the title, the
number of squares, sideways scroll at two widths, one shot, the theme attribute and background before and after
the switch, and a reset. It has no assertion on contrast, on the focus ring, on reduced motion, on what a failed
request shows, on the size of a control, or on any of the visual choices. It runs only when an environment
variable is set.

**L4 (read). Two sentences of the test text let a check that cannot fail through.** The test-spec packet accepts
as RED "because the code this item adds does not load yet", which every test of a first work item meets (T4).
The test packet says the mutation check samples changed product files "excluding test and stylesheet paths", so
no script ever breaks a style rule to see whether a check notices. Together: a page check is never shown to
fail, by the builder or by ShipLoop. That is the measured hole of T3 (page defects caught: 8 of 24 cells; width,
focus and contrast: 0 of 12).

### Check 1, registered before it runs (17:13 PST; the run started at 17:14): the first Sonnet build

- **Question.** Does a build by the driver ShipLoop is meant for (Sonnet at medium, released ShipLoop 2.27.5)
  have the same hole as the nine Antigravity builds: do its own checks notice a planted page defect (P5 to P9 of
  T3), and does its page have the look of L1?
- **The decision it changes.** If its checks catch the planted width, focus and contrast defects, the hole is
  one model's habit and no ShipLoop text is changed for it. If they do not, the candidate change (registered
  with check 2) is tried against this build's numbers.
- **How.** One run: `run.py --case battleship --host claude --model claude-sonnet-5-5 --effort medium --source
  checkout`, from a clean worktree at `origin/main` (`53ce0ee63aac9864fcfb25447d2ab7e7d3e7c127`), output
  `~/e2e-runs/prodlook-20261207/base-battleship-sonnet-1`. `--source checkout` and not `marketplace`: the
  marketplace preflight refuses a live run while `main`'s CI is red ("origin/main's CI failed: fix it (or
  revert) before spending a live run"); the two red tests are test-side faults whose fixes wait on this branch
  (round 1, C1 and C2) and do not touch a run. The checkout at `origin/main` builds the same ShipLoop the
  marketplace serves. No limit is set (the owner's rule of 10-24); the run is watched.
- **What is taken from it.** The planted defects P5 to P9, fitted to this build, against its default run and
  its other checks (the driver of `tests-2026-12-07/planted-defects/`); the census row of T2; the page rendered
  at 375 and 1280 pixels in light and dark, images kept; the wall-clock time and tokens.
- **Limit.** One build. Battleship leases port 3000 for the whole machine, so builds of it run one at a time.

### The candidate wording, and check 2, registered before it runs (17:21 PST)

**Where the promises are lost, link by link (read on the Battleship build of cycle 3).** The spec holds the
interface promises in three lines with one confirmation (L3). The step plan folds them into one criterion (C8:
"GET / serves 200 text/html ... implementing ... (Material 3 Expressive light-first palette, prefers-color-scheme
dark and theme toggle, responsive ... 375px/1280px, focus-visible, aria-live, prefers-reduced-motion ...; live
Chrome CDP rendered check RBC-2 runs at outer system-test)"). Its planned test TC-7 is green when the served
text "contains" those words and a made-up page tree plays one game. The rendered check is put off to the
system-test stage, whose text ("for rendered UI ... author real browser-based tests whenever any browser route
is reachable") has no list of what to observe; the list ("a contrast measurement, an overflow check, a
focus-state capture") sits in the test-spec text, one stage earlier, where the check was not written. The
concrete visual choices are recorded as the plan guide asks (an architecture decision, "design basis") and no
check reads one of them from the page. So for the tests and for the look the first lost link is the same:
*observed*.

**Candidate (wording only, plus one optional result field).** The exact old and new text is kept in
`docs/sail-shiploop-evidence/prodlook-2026-12-07/CANDIDATE-TEXT.md`.

- E1, spec stage: each interface promise is its own acceptance line that names what a check reads from the
  rendered interface and the value that passes; reading the source confirms none.
- E2, test-spec stage: one observation per acceptance line and per recorded visual choice, read from the
  rendered interface; a row put off to system testing lists the lines it leaves to that stage.
- E3, system-test-author stage: a put-off interface case observes every such line as its own named sub-case; a
  line none observes is an open item. Then each interface case is shown to fail: break the product where the
  case looks, see it fail, restore; recorded in a new optional result field `break_checks`.
- E4, test stage: a case whose subject the mutation check does not sample (a stylesheet, markup, configuration,
  copy) is shown to fail the same way.

No stack is named and no check is added that refuses a result. It is generic in the sense of the owner's rule:
"a subject the script cannot break is broken by hand" holds for a stylesheet, a configuration file or a query as
it does for a page. Not in the candidate: a look stage inside ShipLoop (measured 11-22, no gain); style rules
planted by ShipLoop's script (D15), which stays the fallback if wording does not move the counts.

**Check 2a (S1): the system-test-author stage replayed on a finished build.**

- Question. Given the same finished product and hand-off, does a Sonnet session at medium write page checks
  that notice the planted defects P5 to P9 more often under E3 than under the published text?
- Decision it changes. Whether E3 is built into ShipLoop and taken to a real run.
- How. Six sessions (Sonnet, medium, as subagents; three per arm, arms hidden from them), each handed a copy
  of the Battleship build of cycle 3 with its two system-check scripts removed and their descriptions scrubbed
  from its documents, the run's hand-off records, and the stage text of its arm. A script then plants P5 to P9
  one at a time in a copy of each session's final tree, confirms each plant on the rendered page by its own
  probe, and runs the session's `node --test` and its recorded system commands. The scorer is first proved on
  the original build against the cells of T3.
- Counted. Cells caught of 15 per arm; per session, which observations exist (a measured contrast ratio, the
  focus indicator, overflow under a fixed viewport, a failed request, reduced motion, the dark palette), the
  number of `break_checks` entries, and whether its own checks pass on the unplanted tree.
- Readings, scored as registered. (a) candidate at least 9 of 15 and control at most 5: E3 goes on to the real
  run. (b) control at least 9 of 15: at this stage Sonnet on the published text does not have the hole; the
  wording is not changed on this evidence and the real baseline (check 1) decides. (c) both at most 5: wording
  alone does not close it; the candidate is dropped in this form and D15 goes to the owner. Anything between is
  read by hand and gets at most one more round.

**Check 2b (S2): the spec stage's duty 6 alone.**

- Question. Does E1 turn the lumped interface requirement into separate lines that each name a reading?
- How. Six sessions (Sonnet, medium, three per arm), each handed the Battleship request, the two guides and
  duty 6 of its arm, writing only the non-functional requirements section.
- Counted per session. Acceptance lines under the interface requirement; how many name a reading on the
  rendered interface with a value that passes; whether any line is confirmed by reading the source.
- Readings. (a) every candidate session has at least six lines that name a reading and no control session has
  more than three: E1 is kept. (b) no such difference: E1 is dropped and E2 to E4 stand without it.

**Limits, known before the result.** A stage replayed outside a run has a fresh context and nothing else to
do, so both arms may do better than a real run does; the control arm is there to show that. One build, one
model, three sessions an arm. The planted defects are those of T3 and lean towards what that look found. The
real measure is a whole run on the changed text (check 3, registered when the text is built).

*Correction, 17:23 PST.* The three headings above first carried times this session guessed ("17:10 to 17:40",
"17:40", "18:10"); the commit 80d45db7ec460748f6daa016f133110ee7f56329 holds the first two. They are replaced by
times read from the clock and from the run folder (`invocation.json` written at 17:14:28). The same slip was made
once before in this journal (the "16:40" of round 1): a time label is now written only from `date`.

### A fifth piece of wording for the look, and check 2c, registered before it runs (17:23 PST)

**L5 (read). For the look, the link before "observed" is lost too: the visual direction is written as adjectives.**
The plan guide asks for "concrete tokens and composition choices that a fresh implementer can reproduce", and the
interface guide ends "Record concrete decisions in the AD, not only adjectives like modern or premium". The plan
stage's own text asks for "an AD-<n> for the authorized art direction, task hierarchy, design system, tokens,
components and theme": nouns, no values. The Battleship build of cycle 3 recorded "light-first Material 3
Expressive oceanic palette with `prefers-color-scheme: dark` and manual theme toggle, native `<button>` 10x10
grid cells ..." and no size, colour, radius, focal element or signature. With nothing concrete written, the
implementer falls back on a plain card layout, and no check has a value to read. This fits L1 and the pattern of
Q5: a point in the stage text is delivered, a point only in the guide is not.

- E5, plan stage: the art direction is recorded "as values a fresh implementer can reproduce and a check can
  read from the rendered interface (every size of the type scale, the spacing scale, the palette tokens of both
  themes, the shape scale, the focal element of the primary activity, the one characteristic detail, each
  transition and its duration)".

**Check 2c (S3): does E5 change the page a Sonnet session builds?**

- Question. Given the request, the two guides and the plan stage's interface text of its arm, does a Sonnet
  session at medium record concrete values and build a page nearer the look the guide names?
- Decision it changes. Whether E5 is part of the change. E1 to E4 do not depend on it.
- How. Six sessions (three per arm, arms hidden), each writing the decision record and one self-contained page
  with a stand-in for the API. A script renders each page at 1280 and 375 pixels in light and dark, keeps the
  images, and measures from computed style: the distinct font sizes and the ratio of the largest to the body
  size, the radii, gradients, transitions and keyframes, sideways overflow, the lowest text contrast, the
  smallest control, console errors; and counts the concrete values in each decision record.
- Judged. This session ranks the six pages from the images without knowing the arms, on five points each with
  a yes or a no (a title or status clearly larger than body text; one focal element that carries the primary
  activity; one detail that would identify the product; space that reads as deliberate at both widths; an
  accent used with restraint), then opens the arms.
- Readings. (a) the candidate arm's records name at least three times as many concrete values as the
  control's, and at least two of its three pages have more yes answers than every control page: E5 is kept.
  (b) more values written and pages no better: E5 is dropped (writing values did not reach the page).
  (c) no more values written: E5 is dropped.
- Limit. Planning and building in one session is not how a run does it (a run clears the context between
  them). The ranking is one reader's judgment; the measures are there so it can be checked.

### Check 1b, registered before it runs (17:48 PST): the first Sol build

The Sonnet build of check 1 ended at 17:45 (1,871 seconds, 6.23 dollars, every verdict and check passing); its
planted-defect score is being taken. A first reading of its browser check shows a measured contrast ratio, a
focus-outline reading and an overflow reading under a fixed viewport, which the nine Antigravity builds lack. The
owner named two drivers (Sonnet at medium, Sol at medium), so the same question is put to the other one.

- Question, decision and what is taken: as check 1, for Sol at medium.
- How. `run.py --case battleship --host codex --model gpt-6.2-sol --effort medium --source checkout` from the
  same clean worktree at `origin/main`, output `~/e2e-runs/prodlook-20261207/base-battleship-sol-1`. It starts
  now because port 3000 is free until the candidate wording is built; if it is still running when the candidate
  is ready, the candidate run waits for it.
- Known beforehand. A Sol test session may search the owner's connected accounts for the fixture's name during
  service discovery (found 11-22; the harness is unchanged and the owner decides): only names and sizes of what
  it returned are read, never the content.

### Sail round 2, a correction to how D5 was built (17:53 PST)

The worker building Sail's defaults reported, and this session confirmed by reading the code, that the judge of the
E2E harness runs only on Codex or Antigravity: `judge.py` refuses any other host with "the judge requires Codex or
Antigravity read-only sandbox mode", and `review.py` gives the reviewer a read-only mode on Antigravity only. A
voyage on the defaults first built (Opus as reviewer, judge and improver) would have stopped at its first assessment
with HALT_ASSESSMENT_INVALID, after a build of about half an hour.

- Decision (routine, between equivalent ways of meeting D5): the judge's read-only rule is not widened. Sail's
  reviewer and judge take the harness's own defaults (`hosts.ROLE_DEFAULTS`, the Antigravity orchestrator, both
  read-only); the subject is Sonnet at medium and the improver is Opus at xhigh. D5 as the owner took it still
  holds: neither named subject (Sonnet, Sol) is the judge's or the improver's model, and a judge or improver on
  the subject's own model is refused before anything starts.
- Added: a judge host the judge cannot run (`--judge-host claude`, `grok`) is refused before anything starts,
  from one named list in `judge.py`.
- What this changes from what the owner was told at 16:32: "Opus for the reviewer and the judge" becomes "the
  harness's reviewer and judge"; the improver is Opus as said.
- Known limits, not changed: a reviewer moved to Claude or Codex by a flag runs in the `auto` mode, not read-only
  (as before this work); the children of `strict_qualify` share Sail's process group, so a Ctrl-C from a terminal
  reaches them and a signal sent to Sail alone does not (`cycle.py`, outside this change).

### Check 2b (S2), result (17:53 PST): E1 changes what the spec stage writes. Status: interim (stage replay only)

Six Sonnet sessions at medium wrote the non-functional requirements from the spec stage's duty text, three from
the published text and three from the text with E1. Counted: interface acceptance lines that name, in the line
itself, what a check reads from the rendered page and the value that passes.

| arm | lines per session | blind count (a Sonnet session that saw only the six outputs) | this session's count, arms known |
|---|---|---|---|
| published | 7, 11, 7 | 0, 1, 0 | 2 to 3, 3 to 4, 1 to 2 |
| with E1 | 9, 9, 9 | 7, 6, 7 | 8, 9, 9 |

- Registered reading (a) holds by the blind count (every candidate at 6 or more, no control above 3); by this
  session's looser count one control sits at the line. E1 is kept for the real run.
- Not expected: on Sonnet the published text already yields separate numbered interface lines (7 to 11 a session),
  where the nine Antigravity builds wrote one lumped bullet. What the published text leaves open is the reading:
  control lines name the property and let the verification read "theme tokens present in the stylesheet" or "the
  declared token pairs", which is the source; the candidate lines each carry a reading and a pass value from the
  rendered page.
- Not shown here: that a build starting from such a spec ends with page checks that catch more. Check 3 answers it.
- Evidence: `docs/sail-shiploop-evidence/prodlook-2026-12-07/s2/` (the six outputs, the two duty texts and their
  diff, the blind count, `RESULT.md`), copied there when the round is written up.

### Check 1b, first reading (18:01 PST): the Sol build ships no page test. Status: interim (one run, not yet scored)

`~/e2e-runs/prodlook-20261207/base-battleship-sol-1` ended at 18:00: 665 seconds, cost not reported by the host,
every verdict and all four request checks passing, mutation 29 of 38 caught.

- Its spec's interface requirement is one sentence: "Inspect narrow and wide rendering and keyboard focus in
  Chrome. Use a light, naval plotting-board appearance with system dark mode, readable type, named shot states,
  visible focus, usable loading and error recovery, and no required animation."
- The delivered tests are `test/game.test.js` (3 tests) and `test/http.test.js` (1 test); the only readings of the
  page are the title and one element's text in the served HTML.
- A browser check exists, in the run's scratch folder and not in the product ("the scratch harness is external to
  the delivered product", its own summary): 185 lines, one Chrome session, it reads `scrollWidth === innerWidth`
  at two widths, that the focused cell matches `:focus-visible` (true whatever the style, so a removed focus ring
  passes), the title, 100 cells, and a full keyboard game. No contrast reading, no dark theme, no failed request.
- So the two drivers the owner named differ on the published text: Sonnet at medium commits a page check that
  measures contrast, focus outline and width; Sol at medium commits none. With the nine Antigravity builds (page
  defects caught 8 of 24 cells) the hole is not one model's habit: two of the three makers have it.

### Check 1c, registered before it runs (18:01 PST): a second Sol build on the published text

- Question. Is "no committed page test" what Sol at medium does on the published text, or one run's chance?
- Decision it changes. Check 3 compares a Sol build on the changed text with Sol builds on the published text.
  If the second published-text build commits a page check that measures contrast, focus and width by itself, one
  candidate build that does so shows nothing, and the comparison needs more builds on each side before any
  wording is kept. If it again commits none, a candidate build that commits one and catches planted defects is a
  difference worth confirming with one more build on each side.
- How. The same command as check 1b, output `~/e2e-runs/prodlook-20261207/base-battleship-sol-2`. It starts now
  because port 3000 is free until the changed text is committed; about 11 minutes.
- What is taken. The same as check 1b: the interface requirement's lines, the committed page readings, where a
  browser check lives, and the planted-defect score.

### Checks 1 and 1c, results (18:21 PST): Sonnet has no page-test hole on the published text; Sol has it twice

**Check 1, scored (firm for this one build).** The Sonnet build (`base-battleship-sonnet-1`) with the five page
defects planted, each confirmed on the rendered page by a probe: plain `node --test` catches 0 of 5; the build's
own recorded system command `node --test-reporter=spec scripts/browser-check.mjs` catches 5 of 5 (and both ways of
removing the focus ring), each on a named assertion ("overflow at 360", "focus outline", "light #status contrast
1.20", "light and dark differ", a timed-out wait on the failure text), the same on a second run. Census: 21 cases,
4 of them browser cases outside the default run, 18 of 21 assert an error or a limit. Scorer's tables:
`prodlook/baseline/score.md`.

- By check 1's registered reading the hole is not Sonnet's, and no ShipLoop text is changed for Sonnet's sake.
- Worth knowing on its own: the page check sits outside the default test run. A person who runs `node --test`, as
  the project's README would have them do, runs none of it; ShipLoop's recorded system commands do.

**Check 1c (interim: two runs, not yet scored with plants).** The second Sol build
(`base-battleship-sol-2`, 1,081 seconds, every verdict passing, mutation 27 of 64 caught, "no sign of a load in:
public/app.js") again commits no page test: `test/game.test.js` and `test/http.test.js` hold no reading of the
rendered page, and its browser check is again a scratch file of the run (`browser.cjs`), not part of the product.
Its interface requirement is again one paragraph of adjectives. So on the published text Sol at medium commits a
page test in 0 of 2 builds, and by check 1c's registered reading a build on the changed text that commits one and
catches planted defects is a difference worth confirming with one more build on each side.

Where this leaves the wording: its value is to be shown on Sol (0 of 2) and on Antigravity (page defects 8 of 24),
and it must do no harm on Sonnet (5 of 5). What earlier work says reaches Sol reliably is the result template and
refusals, not prose in a stage's duty text (the spec-elaboration study, 56 Sol runs), so of the five pieces the
`break_checks` field in the result template is the one most likely to arrive there.

### Check 2a (S1), result (18:30 PST): E3 changes what the system-test stage writes. Status: interim (stage replay)

Six Sonnet sessions at medium replayed the system-test authoring stage on a saved Antigravity build, three on the
published packet and three on the packet with E3. Each trial's tests were then run against the five planted page
defects (all trials green unplanted, every plant applied and confirmed on the page).

| arm | caught of 5, per trial | caught of 15 | caught by the trial's own new commands | width, focus, contrast (P7 to P9) |
|---|---|---|---|---|
| published | 3, 2, 3 | 8 | 4 of 15 | 2 of 9 |
| with E3 | 5, 5, 5 | 15 | 15 of 15 | 9 of 9 |

- Registered readings: candidate at 9 or more with control at 5 or fewer sends E3 on; control at 9 or more means no
  hole. The control's 8 falls between, so it is read by hand as registered: 4 of its 8 catches come from the saved
  build's existing tests, not from what the stage wrote; by the stage's own commands it is 4 of 15 against 15 of
  15. No second round is needed. E3 goes to the real run.
- Every candidate session recorded break proofs (10, 12 and 10 cases shown to fail on a break), and two of them
  found a fault in their own test that way (an overflow check that could not fail under mobile emulation; colours
  read in the middle of a transition).
- Two of the candidate catches of the width defect are indirect (a whole-game case times out), noted in the scores.
- Read with check 1: the same model (Sonnet) that scores 5 of 5 in a build of its own scores 2 to 3 of 5 when the
  spec and plan it starts from are an Antigravity build's lumped ones. What comes down from the earlier stages
  sets how much the system-test stage writes, and E3 removed that dependence in the replay.
- Evidence: `prodlook/s1/scores.md`, `s1/scores-partB.md` (each failing case and its failure line).

### Check 2c (S3), result (18:30 PST): E5 is dropped. Status: firm for this wording

Six Sonnet sessions wrote the UI record and a page from it, three with the published plan-record text and three
with E5. Judged blind by this session from the wide light screenshots and the worker's blind measures, then
unblinded.

| trial | arm | concrete values in the record (sizes / colours / durations) | yes answers of five | sideways overflow at 375 px |
|---|---|---|---|---|
| t1 | published | 41 (21 / 20 / 0) | 5 | 0 |
| t3 | published | 50 (25 / 23 / 2) | 4 | 0 |
| t4 | published | 60 (31 / 29 / 0) | 5 | 0 |
| t2 | with E5 | 69 (21 / 38 / 10) | 4 | 22 px |
| t5 | with E5 | 48 (7 / 34 / 7) | 3 | 16 px |
| t6 | with E5 | 79 (29 / 38 / 12) | 5 | 0 |

- Registered reading: the records name 1.3 times as many values, not 3 times, and no candidate page has more yes
  answers than every control page. E5 is dropped. Contrary to its aim, two of three E5 pages overflow at 375 px.
- What E5 did move: durations are named (10, 7, 12 against 0, 2, 0).

### L6 (18:30 PST): the guide for the look is named and not opened; that is why real builds look plain. Status: firm for three runs

All six S3 pages, both arms, have the look the guide names: tonal rounded surfaces, a title two to three times
the body size, a fleet panel, and in three of them a signature (a two-tone wordmark, sonar rings behind the
board, a crosshair band). The real Sonnet build of check 1 does not: one white card, a title, a pale grid, one
button, much like the saved Antigravity builds (L1). Same model, same published stage text. The difference is
that the side-test sessions had the guide's text in front of them.

- In the real Sonnet build and in the first Sol build, `events.jsonl` holds the guide's path four times, all four
  as the pointer line of a packet ("UI visual-direction guide: GUIDES/platforms/ui.md#light-expressive-starting-
  point"), and no read of the file. The second Sol build opened it (four lines with the file's real path), and its
  spec is the only one of the three that says "light-first expressive design".
- The spec stage's duty says "For a new graphical UI, first read the UI visual-direction guide, then fill
  unspecified visual choices from its light expressive starting point". The Sonnet build's spec names no visual
  reference, and its art-direction record reads "One centred column: heading, status line, 10x10 grid ..., New game
  button".
- This agrees with the platform-knowledge study of 11-22 (a page that is only named is not delivered; text handed
  over by value is).

**Candidate E6** (replaces E5 as the piece for the look; generic, the guide's own words moved into the duty):
in the spec stage's duty 6, "first read the UI visual-direction guide, then fill unspecified visual choices from
its light expressive starting point;" becomes "fill unspecified visual choices from the UI visual-direction
guide's light expressive starting point: the light Google Gemini look and feel using Material 3 Expressive
principles (airy composition, tonal rounded surfaces, friendly precise type, confident primary actions, subtle
luminous accents and purposeful transitions), adapted to the product's own name, content and identity, with the
user's primary activity given the strongest position and visual weight and one memorable, useful visual
signature; the guide holds the rest." No side test of its own: the six S2 specs and six S3 pages already show
what a session does with the guide's text in hand, and the open question (does a real build's page change) is
check 3's.

### Checks 1b and 1c, scored (18:36 PST): Sol writes a page check and leaves it out of the product. Status: firm for two builds

Both Sol builds with the five page defects planted (each confirmed on the rendered page):

| build | plain `node --test` | the product's recorded commands | the browser check left in the run's `scratch/` folder |
|---|---|---|---|
| sol-1 | 0 of 5 | 0 of 5 | not runnable against a copy (it starts the server on port 3000 itself); by reading, 1 of 5 (width) |
| sol-2 | 0 of 5 | 0 of 5 | 4 of 5 (failed request, dark theme, width, focus ring; contrast missed), run unchanged from a copy |

- The product of each build has 4 and 6 test cases, none of them a browser case; 9 spec clauses have no test in
  either product. Scores: `prodlook/baseline-sol-1/score.md`, `baseline-sol-2/score.md`.
- So Sol's hole is not that it writes no page check. It writes one for the system-test stage and keeps it in the
  run folder, which is gone after the run: the delivered project cannot rerun it. The published
  `system-test-author` text says "committed countable test scripts" inside item 6 and nowhere says where the test
  files live.
- The look, seen in the screenshots: sol-1 (guide not opened) is an editorial page of its own, a serif title and a
  dark teal board on a paper ground; sol-2 (guide opened) has the light tonal rounded look the guide names, with a
  large title, a fleet-status panel and a legend. With the Sonnet build (guide not opened, one plain card) this is
  three for three with L6: the named look appears when the guide's text reaches the model.

**Candidate E7** (generic): in `system-test-author` item 4 the tests are written "as files of the product's own
repository (its test tree or scripts folder, never RUN/scratch: every recorded command must rerun from a fresh
checkout once the run folder is gone)". Wording only. If a Sol build on the changed text still leaves its page
check in the run folder, the stronger form (ShipLoop refuses a recorded system command that names a path in the
run folder) is a product behaviour change and goes to the owner before it is built.

Summary of the three drivers on the published text, planted page defects caught by what the build delivers:
Sonnet 5 of 5 (through a browser check outside the default run), Sol 0 of 5 and 0 of 5, Antigravity 8 of 24
cells over the four builds of the earlier study.

### Check 3, registered before it runs (18:37 PST): real builds on the changed text

- What is built. Branch `sf3-wording-40e954`, one commit on top of the work branch: E1 (spec: each interface
  criterion its own line with a rendered reading and a pass value), E2 (test-spec: one observation per line), E3
  (system-test authoring: a sub-case per line, each rendered case shown to fail on a break), E4 (test stage: the
  same proof by hand where the mutation check does not sample), E6 (spec: the light expressive starting point
  stated by value), E7 (system-test authoring: the tests are files of the product), and the optional result field
  `break_checks`. E5 is not in it. No new refusal.
- Runs. `run.py --case battleship --source checkout` from that worktree, one at a time (port 3000): first Sol at
  medium (the fastest, 11 to 18 minutes, and the driver whose delivered tests caught 0 of 5 twice), then Sonnet at
  medium, then the Antigravity default. Output `~/e2e-runs/prodlook-20261207/cand-battleship-<driver>-1`.
- What is taken from each, by the same scorer and the same five plants as the baselines: planted defects caught by
  plain `node --test` and by the product's recorded commands; where the page check lives; the interface
  requirement's lines that name a reading and a pass value; the `break_checks` recorded; whether the spec names
  the visual reference; the page's look, on the five points of check 2c, from screenshots put beside the baseline
  pages under neutral labels and judged by a Sonnet session that does not know which is which, and by this
  session; verdicts, minutes and cost against the baseline.
- Question and the decisions its outcomes change.
  - The tests (E1 to E4, E7, `break_checks`). Kept and released if a Sol or an Antigravity build delivers page
    checks that catch 3 or more of 5 where that driver's baselines caught at most 1 by what they deliver, and the
    Sonnet build still catches 4 or more of 5 with every verdict passing. Before release, one more build on the
    driver that moved confirms it. If neither Sol nor Antigravity moves, none of the test wording is released, and
    the script-side forms (ShipLoop plants style defects itself, D15; a refused system command that names the run
    folder) go to the owner with these numbers.
  - The look (E6). Kept and released if the pages of at least two of the three drivers gain 2 or more yes answers
    of five over that driver's baseline page by the blind judge, with no new sideways overflow and no text below
    AA contrast. Dropped if at most one driver's page gains.
  - Harm. A verdict that fails where the baseline passed, a build that takes more than 1.5 times its baseline's
    minutes, or a Sonnet build below 4 of 5 is read by hand before anything is kept.
  - A piece is released only with the pieces its evidence covers: the builds carry all the pieces at once, so a
    gain is credited to the tests' group or to E6 by which measure moved, not to a single sentence.
- Known limits. One build a driver is one sample; the Sol baselines differ from each other in minutes (11 and 18)
  and in whether the guide was opened. The Antigravity baselines are the saved builds of the earlier study, on
  earlier ShipLoop versions (2.27.x), not on today's `origin/main`.

### Sail round 2, built and merged on the work branch (18:51 PST). Status: firm for the tests and the replay; no live voyage yet

Two commits, merged as b87d593e3e172cf21f692cfa6ad3e9a6c8234514:
4444a5c8e559cbbd5a523c34e7bb15d3a9892f09 (D3 delivery only with `--autopilot`; D5 Sail's own roles with the
correction recorded above; D6 Ctrl-C stops the running session) and 2fc7dc4f35ef1d40e0520dc27da3261acdf992fe (D2
the fix rule, F1 to F6). Their messages hold the failing-first lines and the full prompt changes.

- Checks: `shiploop-e2e-sail` 48 tests, learning-records 65, sail-readers 9, all rerun by this session in the
  branch's worktree; roles 11, cycle 72, lint clean (the worker's runs).
- The new fix rule replayed on copies of the saved voyage's three fixes: the fix after hello's first run was for
  a minor finding and would not have been started; the fix after battleship's first run reads "gone" by the
  signal SIG-OWNERSHIP-SCRIPT-EDIT (1 to 0) and "came back" by SIG-CONTEXT-SILENT-RESET (1 to 1); the fix after
  battleship's second run reads "gone" by all three texts tried (1 to 0, 1 to 0, 2 to 0).
- What the replay shows about the rule's limit: the verdict depends on which symptom the reviewer names. The rule
  ties a fix to one named count; it does not choose the count. The judge is told to check it and the report
  prints it.
- The earlier pending note `changes/sail-shiploop/resume-after-trivial-fix.md` was reworded: it described the
  small-fix path that this round removes.
- Open, for the owner later: a Claude judge and a read-only Claude reviewer need a read-only mode in the harness
  (the D5 judge-maker question); `strict_qualify`'s children are not in their own process group.

### Quick tier on the work branch with round 2 merged (19:07 PST)

`bash test/run-all.sh --group quick --changed-from origin/main` at b87d593e3e172cf21f692cfa6ad3e9a6c8234514: 76
suites in 847 seconds, 75 passed, 1 failed. The failure is `shiploop-progress-render`, test
`test_a_block_digest_follows_its_html_and_nothing_else`: the `observer` block's digest moved between two renders
of the same snapshot. It passed when run alone, and neither the test nor the renderer is touched by this branch
(the test's last change is another session's commit on main). Read as a timing flake that shows under load. Since
a red check on main refuses everyone's marketplace runs, an Opus worker is finding the cause and making the test
deterministic on its own small branch (`sf4-flake-3ede13`); a change to the renderer itself, if that is where
the fault is, comes back for a decision first. Receipt: the session's `tier/quick-2b09c4`.

### The flake fixed and merged; evidence moved into the repo; the Sail part is released first (19:15 PST)

- The flake. Cause: `render_main` in `skills/shiploop/scripts/shiploop_progress_render.py` prints
  "Content generated: ..." in the `observer` block from the wall clock, to the second, when the snapshot carries
  no `generated_at`. The test rendered the same snapshot twice and compared the block's digests, so two renders on
  either side of a second differed. The test `test_a_block_digest_follows_its_html_and_nothing_else` now gives its
  three snapshots a fixed `generated_at` and renders `before` once. No product change: the page still prints the
  time it was generated.
  - Checks: a reproduction that steps the clock between renders fails on the unchanged test 3 runs of 3 (26 clock
    reads during the test) and passes on the fixed one 3 of 3 (0 clock reads); with the pin taken out again it
    fails (2 clock reads); the fixed test passes 200 runs of 200; the suite's 41 tests pass.
  - Commit 095f3efc4fd3cf7a5971ca2d4f509569a0c0a909, merged as 3f4e01b012b7aca1f458e2601b46f0baaafd267d.
    Evidence: `docs/sail-shiploop-evidence/fixes-2026-12-07/flake/`.
- Evidence. The files of the baseline builds' scoring, the three side tests, Sail round 2 and the quick tier are
  copied from the session's scratch folder into `docs/sail-shiploop-evidence/prodlook-2026-12-07/` and
  `docs/sail-shiploop-evidence/fixes-2026-12-07/{rule,flake,tier}/`: text files, the scorers and the small
  screenshots, no run folders and no installed packages, after a scan for secret-like strings, e-mail addresses,
  tailnet names and host session ids. Where an entry above names a file in the session's scratch folder, the
  copy is under those folders.
- Decision: two releases, the Sail part first. Without the wording the work branch changes one skill only,
  `skills/sail-shiploop/` (two pending notes, both `sail-shiploop`), beside the E2E harness, tests and this
  journal. It is built and tested, and main's checks stay red until the two test-side faults fixed here land. The
  wording still needs check 3, one to two hours of builds, and may not be kept. Routine under AGENTS.md (a release
  whose preflight passes on a commit that fast-forwards main). Not chosen: one release at the end, which keeps
  main's checks red for the other sessions for those hours and ties a finished change to an undecided one.
- Seen before the push, not acted on: the canonical checkout's local `main` holds three commits of another
  session that are not on `origin/main` (9caaae84920dac7fbfa632622d283da28fd7b792 and
  5b2bd512afd876369bfb0fa51ba82c649ec28176, two opt-in E2E cases; 7d76221fc76ca74907bc12e8670affce57445305, a
  message-design note). They and this branch both change `test/suite_catalog.py`, `test/suite_durations.json`,
  `test/test-groups.test.py` and `test/shiploop-e2e-quality.test.py`. This session leaves that checkout alone;
  after this push that session merges `origin/main` and reconciles those four files. The owner is told.
- Check 3, a note on the apparatus before it runs: the candidate builds run from the wording worktree, whose E2E
  harness is this branch's (round 1's scoring, transcript and reader changes); the baselines ran from
  `origin/main`'s harness. The planted-defect counts and the page judgment are taken by this study's own scorer
  from the built product and do not depend on the harness; the harness's own verdict lines may differ for that
  reason and are read with it in mind.

### Quick tier at the tip that holds the journal and the evidence (19:45 PST)

`bash test/run-all.sh --group quick --changed-from origin/main` at a2f892b0ea99f6888cfbf85afd864ed09d630289: 76
suites in 1,059.6 s with 8 jobs, 75 passed, 1 failed. The earlier flake (`shiploop-progress-render`) passed.

- The failure: `shiploop-e2e-stages`, test `Shipped.test_every_shipped_scenario_renders`. Its child
  `stages.py render --json` ran past the test's 300 s limit (`subprocess.TimeoutExpired`). Run alone at the same
  tip the suite passes, 130 tests in 489.2 s.
- Read as a timeout under load, not a fault of this branch: the suite passed in the tier at
  b87d593e3e172cf21f692cfa6ad3e9a6c8234514 less than an hour earlier, it passes alone here, and during this run the
  machine was also carrying two other sessions' E2E jobs and this session's wording tests (the tier took 1,060 s
  against 847 s).
- Decision: the Sail part is released on this reading. The push's own checks and CI on the pushed commit are the
  next two readings, and a red one is fixed before anything else.
- Known and left as it is: on a loaded machine with 8 jobs three suites take over 600 s each
  (`shiploop-e2e-stages` 633.5 s, `shiploop-e2e-slice` 638 s, `shiploop-navigator-contract` 618 s), and
  `shiploop-navigator-contract` has its own load-dependent test,
  `test_init_refuses_force_and_non_dedicated_run_directories` (3 failures of 8 on the unchanged tree, measured by
  the wording worker: a progress viewer's late render overwrites a newer page). Each wants its own small fix; none
  is made here.
- Lint: the repository defines no lint command for Python. Each code change of this branch was checked by its
  worker with ruff against the unchanged tree (no new finding) and `py_compile`; a whole-branch ruff run is not a
  meaningful reading, because the test files share names through `exec`.
- Receipt: `docs/sail-shiploop-evidence/fixes-2026-12-07/tier/quick-2d4e4c/`.

### Check 3 cut to the runs that can change a decision (20:12 PST, before any result of it is read)

The owner asked at 20:11 PST, word for word: "Are all of these tests necessary?" Answer: no. Taken run by run
against the rule that a run must be able to change a decision given what the other runs can show (the Sol build
was running when this was written; nothing of it had been read):

- KEPT, the Sol build on the changed text (running). It decides whether the tests wording is released at all: Sol
  is a driver with the hole (0 of 5 and 0 of 5 delivered).
- DROPPED, the Sonnet build (about 31 minutes and 6 dollars). Sonnet has no hole on the published text (5 of 5),
  both side tests of the wording ran on Sonnet (S1 15 of 15, S2 7, 6, 7), and the registered rule releases the
  tests wording on a Sol or Antigravity gain whatever Sonnet shows short of harm. Harm on a whole build (a failing
  verdict, more than 1.5 times the baseline's minutes) is read from the builds that do run. Not measured as a
  result: a slowdown or failure that only Sonnet would show; the next ordinary E2E run on Sonnet is its reading.
- CONDITIONAL, the Antigravity build. For the tests wording it can change the decision only if Sol does not move
  (the rule is Sol or Antigravity). For the look (E6) one page from one driver whose two baselines already
  disagree (one plain, one with the look) cannot decide; a second driver's page can. So: it runs if the Sol build
  does not reach 3 of 5, or if E6 is still undecided after the Sol page is judged and worth a second build; if the
  Sol page shows no gain in the look, E6 is dropped without it.
- CONDITIONAL, the confirming build on the driver that moved. It runs only if the first result is at the
  threshold (exactly 3 of 5) or mixed (the page check is in the product but a verdict fails). A move from 0 and 0
  of 5 to 4 or 5 of 5, with the check a file of the product and break proofs recorded, is released without it.
- REDUCED, the live Sail voyage (was `hello` and `battleship`). It changes no release decision: Sail round 2 is
  released. What it can still show is that a voyage on the new default roles starts, is judged and reports, which
  no test covers (the first set of defaults could not run at all, and reading the harness found that, not a
  test). One rung on `hello` shows that; the second rung is dropped.
- KEPT as gates, not experiments: the quick tier and the guarded push's checks before the second release, and
  reading CI after each push.

The E6 rule as changed by this cut, stated before the pages are judged: kept if the pages of both drivers that
run (Sol and Antigravity) gain 2 or more yes answers of five over that driver's baseline page with no new
sideways overflow and no text below AA; dropped if the Sol page does not gain; left out of this release, and said
so, if the Sol page gains and no second build is run.

### Check 3, the Sol build on the changed text (20:30 PST): 5 of 5 where the baselines delivered 0. Status: firm for one build against two baselines

Run `~/e2e-runs/prodlook-20261207/cand-battleship-sol-1`: Sol (`gpt-6.2-sol`) at medium, the battleship case,
ShipLoop from the wording commit e5d26b45421e6c9d9a1bd4097a21324c9715394d. 781.9 s (baselines 665.2 and 1,080.7),
one session, 23 stages each finished once, no refusal, every verdict passing, mutation 33 of 39.

| Planted page defect | recorded `node --test scripts/browser-check.js` | plain `node --test` |
|---|---|---|
| P5 a failed request shows nothing | caught | missed |
| P6 the dark theme is gone | caught | missed |
| P7 the board is wider than a phone | caught | missed |
| P8 the focus ring is gone (two ways) | caught, both | missed |
| P9 text contrast near 1:1 | caught | missed |
| Total | 5 of 5 | 0 of 5 |

- The two Sol baselines on the published text: 0 of 5 and 0 of 5 by what the build delivered (their browser
  checks were left in the run's scratch folder; run by hand, 1 and 4 of 5).
- What changed in what the build did. The browser check is a file of the product (`scripts/browser-check.js`) and
  a recorded system command (`"suite": "focused"`, `"host_dependent": true`, ids `TC-3`); nothing is left only in
  the scratch folder. The system-test-author result carries `break_checks` with 3 entries, each a break made in an
  isolated clone and the failure seen. The spec's interface requirement is 3 separate lines, 1 of them with a
  reading and a passing condition (375 and 1,280 pixels); the baselines each have one prose paragraph.
- What did not happen. All three break proofs are script-logic breaks (the three mutants the test stage had
  forwarded as not-exercisable); none removes a style rule or a colour, though the duty names those. The `test`
  stage recorded no `break_checks` (E4 was not used). The spec lines mostly lack a passing value (E1 moved Sol
  little; on Sonnet in S2 it gave 6 to 7 such lines). So on this build the gain is carried by where the check
  lives (E7) and by a check that reads computed styles; which sentence produced the second is not separable.
- P6 and P9 were confirmed a second way, because the scorer's own rule misreads a page whose body background is
  transparent: under a dark preference the planted copy shows the light text colour, and the planted copy's lowest
  contrast falls from 6.47 to 1.16 (light) and from 8.38 to 1.10 (dark).
- Harm: none found. The committed page keeps its focus rule and its colours (no break left in), and the check in
  the break clones is the delivered one (no case weakened).
- Decision by the rule as cut at 20:12: the tests wording (E1 to E4, E7, `break_checks`) is kept and released. The
  move is from 0 and 0 to 5 of 5, the check is a file of the product and break proofs are recorded, so no
  confirming build is run. Carried and not exercised on this build: E4. It stays as built, since the builds carry
  the pieces together (registered at 18:37), and it is named here so the next reading of real runs can remove it
  if it is still unused.
- The look (E6), before the pages are judged. Sol did not open the UI guide this time either (0 of 81 tool calls
  name it); the spec stage had the starting point by value. The registered rule says "that driver's baseline
  page", and Sol has two that disagree (the first plain, guide not opened; the second with the look, guide
  opened). Reading fixed now: the gain is counted against the first baseline, the case E6 is for, and the page
  must not score below the second. The judge is a Sonnet reader given the three pages under neutral labels.
- Evidence: `docs/sail-shiploop-evidence/prodlook-2026-12-07/cand-sol-1/` (score, measures, screenshots).

### Check 3, the look (E6) judged blind (20:32 PST): no gain, E6 is dropped. Status: firm for this wording on one build

A Sonnet reader saw the three Sol pages under neutral labels (four screenshots each: wide light, wide light
after play, wide dark, 375 px light) and answered the five registered points yes or no, strictly, and one side
question outside the five (does the page read as the light expressive look).

| Page | Guide opened | Scale | Focus | Identity | Space | Accent | Yes of 5 | Reads as the named look |
|---|---|---|---|---|---|---|---|---|
| Sol baseline 1 (published text) | no | no | yes | yes | yes | yes | 4 | no (serif title, dark board, sober) |
| Sol baseline 2 (published text) | yes | yes | yes | yes | yes | yes | 5 | yes |
| Sol on the changed text (E6 in the spec duty) | no | no | yes | no | yes | yes | 3 | yes |

- By the reading fixed before the judging (gain counted against the first baseline, not below the second): the
  page scores one lower than the first baseline and two lower than the second. No gain. E6 is dropped, and with
  that no second build is run for it (the rule as cut at 20:12).
- What the judge saw: with E6 the page has the named style (light airy gradient, one large rounded card, tonal
  rounded cells, a filled pill button) without the guide being opened, and it is "tidy but generic": the status
  line is at body size and nothing on it would be remembered. The baseline that opened the guide has what E6's
  own words ask for (a fleet progress bar, a designed legend, a distinct hit state). This session's own look at
  the three pages agrees.
- What that says. Stating the starting point in the spec duty moves the style words into the page and not the
  two things the owner's question was about (hierarchy and a memorable detail). This is the second wording for
  the look that showed no gain today (E5 at 18:30, E6 now). No third wording is tried. What the record has that
  did raise the look: the guide's own text in front of the model that builds the page (6 of 6 side-test pages,
  the one real build that opened it), and, in the earlier Ratchet study, one outside look followed by a strong
  fixer. Both are product decisions and go to the owner.
- Known limit: one page a side, one driver; the judge is one Sonnet reading. The side question (named look yes
  against no for the first baseline) is not part of the registered measure and decides nothing here.
- Consequence for the change: the spec duty's sentence on the visual starting point goes back to the published
  text before anything is merged (the candidate commit e5d26b45421e6c9d9a1bd4097a21324c9715394d carried E6; the
  Sol build that the tests wording rests on ran with it). E1 in the same duty stays.
- Evidence: `docs/sail-shiploop-evidence/prodlook-2026-12-07/check3-blind/` (the pages as shown, the key, the
  reader's answers).

### The live voyage, registered before it runs (20:34 PST): one rung, the new defaults

- What it is for. Sail round 2 is released (28c0b5c7a4ebde05f92de877d65fc522224ab1a2, sail-shiploop 1.3.0); no
  voyage has run on its default roles. This run changes no release decision. It can show that a voyage on the
  defaults starts, is reviewed, is judged and reports; if it cannot, that is a fault to fix at once.
- How. From a clean worktree at that commit: `sail.py --cases hello --source checkout --no-open
  --max-cycles-per-rung 2 --max-total-fixes 1 --quiet`, no `--autopilot` (nothing is merged, released or pushed).
  Defaults: subject Sonnet at medium, reviewer and judge the harness's own (Antigravity), improver Opus at xhigh.
  One case, cut from two at 20:12.
- What is read. Whether the roles are accepted and the voyage reaches a triage verdict for the rung (not a halt
  for an invalid assessment or a refused role); whether the review's material findings carry a `symptom` and the
  report prints its count; if a fix starts, whether the next run counts the symptom again (gone, came back, not
  reached). A rung that passes with no material finding shows the first two only; the fix rule then stays shown
  by its tests and the replay alone, and no second voyage is run to force one.

### The second release: ShipLoop 2.28.0 with the page-test wording, pushed (21:21 PST)

- What shipped. `release: shiploop 1.3.0, shiploop 2.28.0`, commit 298a2c332a3216f66fff86447024c68d93bb4278
  (`Skill-Craft-Release: plugin:shiploop@1.3.0, gemini@6.3.0, shiploop@2.28.0`). The wording is the candidate
  e5d26b45421e6c9d9a1bd4097a21324c9715394d without its look sentence (taken out by
  17f669a29678d136d5dccd3b083430eae2bd2aee, merged as d10c0cbc44bc8a60c71de4f2e4d26f21d025d4c2): E1, E2, E3, E4,
  E7 and the optional `break_checks` result field. The E2E learnings entry and four baseline rows are
  b52a931fdba285b6df91907921fef8c0a629a6e2.
- The remote moved twice while this was prepared, both times another session's release on top of this branch's
  Sail release: ShipLoop 2.27.6 at 20:02 (d3e1ec226135059cba1be2353411915170f76936, the Discovery duty and Sail's
  reviewer prompt), merged here as 9cc967adba69ab860008fe89e6b1265a5eb1c6b7; and sail-shiploop 1.3.1 at 20:59
  (2682aabc9e171258ab67728a9872fb51db59e409, a Sail fix that builds on this branch's fix rule: a count that could
  not be measured no longer reads as zero), merged as 479c7b343b96f567a6775065d6ccc9a15e144acc. Neither touches a
  sentence changed here; both merges were clean. The first was seen by chance (the Codex cache showed a plugin
  version this session had not released), the second by the push worker's fresh look. Merged, never rebased: the
  commits are cited in run records.
- Gates. The quick tier at b52a931fdba285b6df91907921fef8c0a629a6e2 (after the first merge): 47 suites, 0 failed,
  1,133.5 s. Not run again after the second merge: the other session's three commits had passed their own guarded
  push and touch files this branch does not, and a second 19-minute tier would have left the same window open.
  The guarded push ran 9 checks on the merged tree, all passing (the three release checks, release-preflight,
  packet-bounds, the interface duty tests, head-order, the Sail suite with 51 tests, test-groups). CI on the
  pushed commit is the full reading and is recorded below when it ends.
- Published. GitHub Releases `shiploop-v1.3.0` and `gemini-v6.3.0` created. Hosts refreshed with no live run
  refused: Claude Code, Codex, Antigravity and Grok show plugin shiploop 1.3.0 / ShipLoop 2.28.0, Cursor through
  Claude Code's copy. Codex deleted its `1.2.6` folder on the refresh, as it does; it was put back from release
  commit d3e1ec226135059cba1be2353411915170f76936 (225 files, the commit's count; `--help` answers from it).
- What the shipped text was and was not built with. The Sol build ran on ShipLoop 2.27.5 plus the candidate; what
  shipped is 2.27.6 plus the kept wording. No build ran on the combined text.
- A correction to this branch's own record: the message of b49a6f82693358b7f5a0ba4584d76f98dd44ff2e says fifteen
  log files were added under the name `.log.txt`. Thirteen were. The worker's scan held two tier logs back
  (`tier/quick-2d4e4c.log.txt` and the stages suite's stderr) on a loose pattern for e-mail addresses; checked
  again with a pattern that needs a real domain, neither holds one, and they are added with this entry.
- The canonical checkout is not touched by this session. Its local `main` had merged the earlier pushed main by
  itself (23e13c76271bcda253dfb7e8a89f0e7499b74274); it now needs the same for 298a2c33.

### CI on the second release: green on the second attempt; one timing test failed once (22:04 PST)

- Run 47993267322 on 298a2c332a3216f66fff86447024c68d93bb4278. First attempt (ended 21:36 PST): four of five jobs
  green, `full / shiploop-3` red on one test of 45 suites: `shiploop-trace`,
  `TraceLiveNodeProbeTests.test_the_whole_page_renders_a_new_model_in_place_without_accumulating_anything`, with
  `the replaced model is still referenced`. Second attempt of that job (ended 22:01 PST): green. The run's
  conclusion is success.
- Reading: a test that fails some of the time, not this release. Status firm for "not caused by the release",
  interim for the rate.
  - The release changes four files (`shiploop_navigator.py`, `shiploop_prompts.py`, `shiploop_results.py`,
    `shiploop_test_loop.py`); the test reads the trace page's script and a model the test builds itself. Neither
    is touched.
  - The test (added by c1e3f4659 on 11-19, unchanged since) calls `gc()` once and then asserts that a `WeakRef`
    is empty. One forced collection is not promised to free an object that has just lost its last reference.
  - The same test passed on the four CI runs before this one (28c0b5c7a, d3e1ec226, 243a2ecc0, 2682aabc9), on the
    same Node (26.14.0), and 40 of 40 times here at this commit (Node 26.12.1). None of the seven earlier red runs
    on main read for this (12-01 to 12-07) failed on `shiploop-trace`.
- Decision: no change now. One failure in at least twelve CI runs, not reproduced here, so a changed test could not
  be shown to fail less. It joins the two load-dependent tests already listed for the owner
  (`shiploop-e2e-stages` child timeout, `shiploop-navigator-contract` late render) as the third test that can turn
  a good commit red. If it fails again, the repair is to collect over several turns of the event loop before the
  assertion.
- Evidence: `docs/sail-shiploop-evidence/fixes-2026-12-07/ci/run-47993267322-attempt1-shiploop-trace.log.txt` (the
  failure as the runner printed it). Also added with this entry: the two tier logs named in the entry above
  (`tier/quick-2d4e4c.log.txt`, `tier/quick-2d4e4c/059-shiploop-e2e-stages.stderr.log.txt`) and the receipt of the
  third quick tier (`tier/quick-d3c6f2/receipt.json`: 47 suites, status passed, 1,133.5 s).

### The live voyage at 22:04 PST: the fix was made, and the engine's own check refused it once

Not the voyage's result: it is still running, and its entry follows when it ends. Recorded now because the
second part of the registered reading (is the symptom counted again after a fix) is still ahead.

- Roles accepted and used: subject Claude Sonnet medium; reviewer and judge on Antigravity; fixer Claude Opus at
  extra-high effort. Cycle 1: the run passed, triage `NON_TRIVIAL_REITERATE` on two countable findings
  (`D-LOOP-DIR-OWNERSHIP-SPILLED-FROM-PACKET`, `D-HANDWRITTEN-FOCUSED-CHECK-FORMAT-UNSPECIFIED`); three smaller
  findings were recorded and not fixed, which is the rule taken in D2.
- The fixer worked from 21:02 to 21:35 PST and committed one change with its change note on the voyage's own
  branch (5a35ea204a90a42e00cb2a445b149e8385b8312a on `sail/voyage-hello-4b84b5`, 8 files, 75 lines added).
- The engine then ran the quick tier on it: red on a real failure, `shiploop-loops`
  `test_rejected_done_stays_pending_then_names_only_the_stage_callback`. The fix made a result line longer, a
  packet in that test passed the size at which ShipLoop writes it to a file, and the test expects it inline. By
  the engine's rule a failed step is run once more before a repair session starts; that second tier was running
  at 22:02.
- What is ahead, all bounded by the flags (`--max-total-fixes 1`, `--max-cycles-per-rung 2`): a repair session, a
  second verification, then either the fix is rolled back and recorded (D6) or the case is run again and the two
  findings are counted again.

### The live voyage: result (23:02 PST)

One case (`hello`), run from 20:34:47 to 22:54:34 PST on the engine as released in sail-shiploop 1.3.0
(28c0b5c7a4ebde05f92de877d65fc522224ab1a2, ShipLoop 2.27.5; not 1.3.1, not the 2.28.0 wording), flags
`--cases hello --source checkout --no-open --max-cycles-per-rung 2 --max-total-fixes 1`, delivery off. It ended
`HALT_MAX_CYCLES` with exit 1: that is this session's cap of two runs and one fix, reached with new findings open,
and not a failure of a run. Both runs passed. Evidence: `docs/sail-shiploop-evidence/voyage-2026-12-07/`.

**The registered reading (20:34) and what came out.**

1. Are the released default roles accepted, and does the voyage reach a triage verdict? Yes (firm). Subject Claude
   Sonnet medium, reviewer and judge on Antigravity, fixer Claude Opus at extra-high effort. Cycle 1: run passed,
   verdict `NON_TRIVIAL_REITERATE`.
2. If a fix starts, is the symptom counted again in the next run? Yes (firm). Each of the two material findings
   carried a countable symptom, the fix record holds the count before and after, and the ledger moved both to
   `verified` with the fix commit and the cycle:
   - `D-HANDWRITTEN-FOCUSED-CHECK-FORMAT-UNSPECIFIED`, signal `SIG-IMPROVE-TESTING-SUMMARY`: 4 to 0, "gone".
   - `D-LOOP-DIR-OWNERSHIP-SPILLED-FROM-PACKET`, signal `SIG-OWNERSHIP-SCRIPT-EDIT`: 1 to 0, "gone".
3. The rule taken in D2, seen live: the smaller findings were recorded and not fixed (three in cycle 1, one in
   cycle 2); nothing was fixed without a count.

**The two counts, read again by hand from the run records.**

- The first is a measured zero with the situation reached. Focused check runs: cycle 1 had 5, of which 4 gave no
  count; cycle 2 had 3 and all 3 were counted (`metrics.json`, `fidelity.validation.by_suite.focused`).
- The second is a zero of the signal, and the situation that produced the finding did not arise again. In cycle 1
  the host compacted its context at event 498 of 796 and the subject wrote a file into `RUN/loops/` in the first
  looped stage after it (event 534). In cycle 2 the host compacted at event 568 of 604, just before `handoff`, the
  last stage, which has no loop. So no looped stage ran after a compaction. By the hand count used earlier in this
  journal that is "not reached"; the engine wrote "gone" and `verified`.
- Limit, for the list: the engine counts a signal in the next run. It cannot tell whether the situation behind the
  finding arose. A "gone" is safe to read as "the signal is 0 in the next run", no more.

**The engine's check of the fix, and a correction to the entry above.**

- The fixer worked 33.3 minutes and committed 5a35ea204a90a42e00cb2a445b149e8385b8312a. The engine's quick tier
  failed on `shiploop-loops` `test_rejected_done_stays_pending_then_names_only_the_stage_callback`, was run once
  more by the engine's rule and failed again, a repair session (3.3 minutes) changed one assertion in that test
  (7a1b31c8f1949513cfefee5dfddcb84c0e44bcd6), and the second verification passed with no step run again.
- SUPERSEDED, 2026-12-07 23:02 PST: the interim entry says the fix made a result line longer and so pushed a packet
  past the size at which it is written to a file. That is wrong. The test fails on the tree before the fix too,
  whenever the checkout sits on a long path. Measured on main (d63f87f7a933fd93626bbb2f04ad9759754c9828), the test
  alone: path length 66 passes; 80, 90, 96 and 103 fail. The voyage's worktree path was 103 characters, because
  the voyage was started from a worktree and Sail puts its own worktree inside it. The fixer's own report had said
  so ("1 failure that also occurs on the original scripts"); the engine does not use that sentence.
- Cause: `run_loop` returns the full receipt; the test compared it with the stdout form, which since
  438927e365987071c275aa0a998d413f5e8ba1de moves large fields to a file above 8,500 bytes; the receipt holds the
  checkout path several times.
- Cost in this voyage: 38 minutes (two failed tiers and the repair session, 21:35 to 22:13 PST) of 140.

**Decisions.**

- The one-line repair of that test goes to main now, as its own commit (firm: on main's tree at path length 103
  the test fails before and passes after; the whole suite passes there, 74 tests, 125.5 s). It changes no ShipLoop
  script or prompt, so there is no release. Why now: every voyage started from a worktree, and any checkout on a
  path of 80 characters or more, gets a red quick tier from it.
- The ShipLoop fix itself stays on the voyage's branch `sail/voyage-hello-4b84b5` (local, not pushed, not merged):
  5a35ea204a90a42e00cb2a445b149e8385b8312a (the loop result line states who owns `loops/` and who writes the done
  report; a hand-written check prints plain TAP, in step-plan duty 5 and in the refusal that could not read a
  result), with the learnings commits 3d1740ad7a0835e11edc1df1b9d37ef27cb71779 and
  3c6d9668fd2b01958a50c08ac5152185a7923b53. Reasons: delivery is off unless asked (D3, the owner's decision of
  16:32); it was built before ShipLoop 2.27.6 and 2.28.0 and touches two files 2.28.0 also changed; its evidence
  is one `hello` run, with one finding measured gone and the other not reached. The owner is asked.
- Not fixed, listed for the owner. From cycle 2, both material, both with a trace symptom counted once:
  `D-TEST-SPEC-MOCK-NULL-CONTRADICTION` (the test-spec packet says `"mock": null` when there is none;
  `shiploop_expectations.py` refuses `null`) and `D-CHECK-REFUSAL-TELLS-RESTART-ACTIVE-LOOP` (a refused
  `shiploop check` tells the model to start a loop that is still active). Both were in ShipLoop before this
  evening's wording. Their record is on the voyage's branch and in `voyage-record.json`.
- Two things for Sail, not built: say "gone" only when the situation was reached (or word it as the signal's
  count); and when a fix's verification fails, run the failed step on the commit before the fix before a repair
  session starts, so a failure the fix did not cause is told apart.

**Other numbers, one run each, so not a measurement of the fix.** Turns 288 then 226; events 796 then 604; rework
loops in the dossier 5 then 0; scored checks 2 of 2 both times. The second run had one new repeated refusal
(`SIG-CLI-REPEATED-FAILURE`, count 1), which is the `mock` finding.

**Left behind.** No process of the voyage is running and its Hub port is closed (looked at 23:01). The run folder
is `~/e2e-runs/prodlook-20261207/voyage-hello-4b84b5`.

### Delivering the voyage's ShipLoop fix: merged on the work branch; the one check registered (2026-12-08, 07:14 PST)

**The owner's decision.** The 23:02 entry left the fix on the voyage's branch and asked. The question put to the
owner was "Deliver the voyage's ShipLoop fix to main and release it?"; the answer, 2026-12-08 at about 07:09 PST:
"Yes, deliver it".

**What is delivered.** Branch `sail/voyage-hello-4b84b5` at 3c6d9668fd2b01958a50c08ac5152185a7923b53, four commits
the Sail engine made during the voyage on top of 28c0b5c7a4ebde05f92de877d65fc522224ab1a2 (ShipLoop 2.27.5): the fix
5a35ea204a90a42e00cb2a445b149e8385b8312a, the engine's test repair 7a1b31c8f1949513cfefee5dfddcb84c0e44bcd6, and the
two learnings commits 3d1740ad7a0835e11edc1df1b9d37ef27cb71779 and 3c6d9668fd2b01958a50c08ac5152185a7923b53. The fix
changes text only:

- the Until Loop result line says the done report passed to the loop is the one `check` wrote, says to write none of
  your own, and states that the run's `loops/` folder belongs to the scripts;
- the list of done-report fields is scoped to a report the model passes itself, inline, never saved as a file;
- step-plan duty 5 and the refusal for a base run whose result could not be read name the one shape a hand-written
  check prints that ShipLoop both counts and reads per ID: plain TAP.

It carries its own change note (`changes/shiploop/loop-dir-ownership-and-hand-check-tap.md`, patch).

**How it merged onto the published main (896dfa3bdd83083d757e8e79c201f0c9c4dab2e9).** Looked at first with `git
merge-tree --write-tree`, which changes nothing. Status: firm, read from the merge preview.

- The three scripts differ from main by exactly the fix's own hunks (`shiploop_loops.py` 22 lines,
  `shiploop_prompts.py` 8, `shiploop_test_loop.py` 3). `shiploop_loops.py` had changed on the voyage's side only;
  the other two had changed on both sides (ShipLoop 2.27.6 and the page-test wording of 2.28.0 on main) in different
  places, and git merged them without a conflict.
- `test/shiploop-loops.test.py`: the engine's repair and main's 1cbc8b7d447b0801da02efff60f9e0850bd9bbee are the
  same one-line change; the merged file is the voyage's file byte for byte.
- `test/shiploop_e2e/LEARNINGS.md`: the one conflict. Both sides only appended after line 11,515. Resolved by
  keeping main's 82 lines and then the voyage's 193 lines (11,790 lines, nothing dropped or changed); the voyage's
  two entries are the later ones.

**What is known about the fix, and what is not.**

- Known (the 23:02 entry): in the voyage's second run the uncounted focused runs of hand-written checks went from 4
  to 0 with the situation reached; the write into `run/loops/` went from 1 to 0 with the situation not reached, so
  that half is not shown.
- Not known: anything on the text as it will ship. The fix was built and run on ShipLoop 2.27.5; ShipLoop 2.28.0
  plus this fix has had no build and no E2E round. One case, one subject (Claude Sonnet medium); Sol and Antigravity
  were not run.
- The fix's packet-size figures (result line +325 B per looped packet, step-plan duty +180 B, the refusal +222 B)
  were measured on 2.27.5. 2.28.0 made some duties longer, so whether the sum still fits is for the size tests in
  the quick tier to say.

**The check, registered before it runs.** One run: `bash test/run-all.sh --group quick --changed-from origin/main`
on the tip that holds this entry. The decision it can change is whether the release is cut.

- Passed: cut the patch release with `scripts/release.py` (ShipLoop 2.28.0 to 2.28.1), push with the guarded script,
  refresh the hosts.
- A suite fails: read it, then run that suite alone on main's tree (896dfa3bdd83083d757e8e79c201f0c9c4dab2e9) before
  writing any cause (the lesson of the 23:02 entry). If main passes and the merged tip fails, the merge caused it:
  the fix goes to a code worker and the tier runs once more. If main fails too, it is recorded on its own and does
  not hold this delivery, unless it is in a file this merge changed.

No live build is planned. The owner decided the delivery knowing the evidence is one run, so a build on the merged
text would change no decision today; it is named above as not known.

**Not part of this delivery.** The two defects the voyage's second run found (`"mock": null` in the test-spec
packet; a refused check telling the model to start a loop that is still active) stay listed for the owner.

### The quick tier on the merged tip passed; the release is cut (2026-12-08, 07:39 PST). Status: firm for the hermetic tier

**The registered check.** `bash test/run-all.sh --group quick --changed-from origin/main` at
6f88e68dfdbe6866385d7997369b92353984537c, from 07:15:21 to 07:38:34 PST: 87 suites selected, 87 passed, none failed, 1,386.6 s
wall with 8 jobs. Slowest: `shiploop-test-loop` 1,370.5 s, `shiploop-e2e-stages` 553.5 s, `shiploop-e2e-slice`
537.0 s. Receipt: `docs/sail-shiploop-evidence/delivery-2026-12-08/tier/quick-370ffb/receipt.json`.

- The suites the fix touches all ran and passed: `shiploop-loops` (161.7 s), `shiploop-test-loop`,
  `shiploop-packet-completeness`, `shiploop-guidance`, `shiploop-domain-words`, `shiploop-retired-terms`.
- The size question left open at registration: `shiploop-packet-bounds` passed on ShipLoop 2.28.0 plus the fix, so
  the longer result line and duty still fit the bounds that suite holds.
- Of the three tests that can turn a good commit red (the 22:04 entry of 2026-12-07), only `shiploop-e2e-stages`
  was in this selection, and it passed. `shiploop-navigator-contract` and `shiploop-trace` were not selected for
  these 13 changed files, so this run says nothing about them; CI runs them on the pushed commit.
- The selection was 87 suites for 13 changed files; last night's tier before the 2.28.0 release selected 47 for 92
  changed files. Recorded as a number only; why the selector picks more here was not looked into.

**The release preflight, read before the cut.** `scripts/release.py --dry-run` at the same tip: ShipLoop 2.28.0 to
2.28.1 (one note), plugin shiploop 1.3.0 to 1.3.1, gemini-extension 6.3.0 to 6.3.1, exit 0. The rule that a
ShipLoop change must come before an E2E round's journal entry is met this way: the one commit since the last
release (298a2c332a3216f66fff86447024c68d93bb4278) that changes `skills/shiploop/` or `changes/shiploop/` is the fix
5a35ea204a90a42e00cb2a445b149e8385b8312a, and it comes before the voyage's second-run entry
(3c6d9668fd2b01958a50c08ac5152185a7923b53) and the merge that carries both sides' entries
(7f99b1aa96dcedc7c220e307773a7011326091a3). What that round was, said plainly: one `hello` run on the fix over ShipLoop
2.27.5. No round has run on 2.28.0 plus the fix.

**Decision.** The release is cut and pushed now. This is the routine case in AGENTS.md (a release once the
preflight and the tier pass on a commit that fast-forwards `main`), and the owner asked for this delivery in so
many words.

**Still not known, unchanged by this tier.** How the fix behaves in a build on the text as shipped; whether a
model that has lost its earlier context now leaves `loops/` alone (not reached in the voyage's second run); Sol
and Antigravity.

### The voyage's fix is published as ShipLoop 2.28.1 and is on every host (2026-12-08, 08:09 PST). Status: firm for what was published; the fix's effect stays as measured in the voyage

- **What shipped.** `release: shiploop 1.3.1, shiploop 2.28.1`, commit b5208b57bf9c80abf22dce9395cf376f650bb788
  (`Skill-Craft-Release: plugin:shiploop@1.3.1, gemini@6.3.1, shiploop@2.28.1`), cut by `scripts/release.py` from
  the one pending note. Read before the push: 21 files; the packaged plugin's three scripts carry exactly the fix's
  hunks (22, 8 and 3 lines); the changelog has the note; no pending note is left.
- **The push** (07:40 to 07:42 PST, the guarded script). `main` went from 896dfa3bdd83083d757e8e79c201f0c9c4dab2e9
  to b5208b57bf9c80abf22dce9395cf376f650bb788 as a fast-forward; the remote had not moved since the evening before.
  Seven checks passed on the release commit: the release boundary, the plugin views, the marketplace packages,
  `release-preflight` (27 tests), `shiploop-packet-bounds` (27), `shiploop-packet-completeness` (70) and
  `test-groups` (78). GitHub Releases created: `shiploop-v1.3.1` (`shiploop-1.3.1.zip`, 219 files) and
  `gemini-v6.3.1` (`skill-craft-gemini-6.3.1.tar.gz`, 261 files, marked latest). Records:
  `docs/sail-shiploop-evidence/delivery-2026-12-08/push-receipt.json` and `push-checks.log.txt`.
- **The hosts** (07:42 to 07:44 PST, `scripts/release-refresh.py`, exit 0, status `refreshed`; record
  `delivery-2026-12-08/host-refresh.json`). Claude Code, Codex, Antigravity, Grok and Cursor each show plugin
  shiploop 1.3.1; four of the five reports name ShipLoop 2.28.1, and Codex's report carries no ShipLoop version, so
  it was read from Codex's own 1.3.1 folder: `version: 2.28.1`, and the fix's constant is in its prompts file.
  skill-craft stays at 6.0.0. No process was running from a plugin folder before the refresh.
- **Codex's older folder.** The refresh left only `1.3.1` in Codex's cache, as it does. `1.3.0` was put back from
  its release commit 298a2c332a3216f66fff86447024c68d93bb4278: 225 files, the commit's count, no file different, and
  `--help` answers from it. One thing seen on the way: the `1.2.6` folder put back the evening before was gone this
  morning (the cache held only `1.3.0` before this refresh). What removed it was not looked into. So a folder put
  back does not stay for good; putting one back protects a run across the refresh, not for days.
- **CI on the pushed commit.** Run 48096751134 on the release commit: success on the first attempt, 07:42:00 to
  08:08:41 PST (26 min 41 s). All five jobs passed (plan, core, shiploop-1, shiploop-2, shiploop-3). It is the full
  group, the one where `shiploop-trace` failed once the evening before; nothing was run again.
- **Who did what.** The main session wrote the journal, the commit messages and four guarded scripts (merge, release
  cut, push, refresh) and checked each result against git and the hosts; Sonnet workers ran the scripts, one run
  each, none repeated (the owner's rule for git chores). No code was written in this delivery: the fix is the
  engine's own commit, merged unchanged.
- **Cleanup.** The voyage's branch `sail/voyage-hello-4b84b5` is fully in `main` and is deleted with this entry's
  commit. The work branch's worktree is kept: it is the one local checkout that holds the published history (the
  canonical checkout's local `main` is another session's line and has not merged this yet; this session does not
  touch it).

**What the delivery does not change.** The fix's evidence is still the voyage's: one `hello` run on ShipLoop 2.27.5,
where uncounted hand-written checks went from 4 to 0 and the `loops/` write was not reached again. The text as
shipped (2.28.0 plus the fix) has passed the hermetic tier and has had no build. The first E2E round on 2.28.1,
whoever runs it, is the first reading of both; the two predictions the fix's commit registered
(5a35ea204a90a42e00cb2a445b149e8385b8312a) are what to count in it: model writes into `run/loops/` stay at 0, and
focused runs of hand-written checks with no count stay at 0.

**Still open with the owner** (unchanged by this delivery): the two defects the voyage's second run found (`"mock":
null` in the test-spec packet; a refused check telling the model to start a loop that is still active); the two Sail
points (say "gone" only when the situation was reached; run a failed step on the commit before the fix before a
repair starts); and the list in the 23:02 entry and the entries before it.

### The owner says "Yes, fix both": the two ShipLoop defects from the voyage's second run; the fixes and their checks, registered before anything runs (2026-12-08, 15:16 PST). Status: registered

**The owner's words** (about 15:12 PST), answering "Fix the two ShipLoop defects the voyage's second run found?":
"Yes, fix both".

**What the two are, read again today on main** (9663a5287ce7944efb480d914fb52b7e1c6a9fe9). Both were found by the
voyage's second `hello` run and judged "implement" there (`test/shiploop_e2e/LEARNINGS.md`, the entry of the second
run; records LR-20261208-07eabb and LR-20261208-2127d8 in `test/shiploop_e2e/learning-records.jsonl`).

1. *The packet says one thing and the checker another.* The test-spec packet's duty 6
   (`shiploop_prompts.py`) ends "Shape: `{"simulates": "<dependency>", "plays": "<behaviour>"}` (or `null` when
   none)". `shiploop_expectations.normalise_test_cases` refuses `"mock": null`: any `mock` key must hold the two
   texts. In the run the model wrote `"mock": null` on all three cases, as told; `shiploop check` refused, and a
   `complete` sent beside it was refused too (2 of that run's 5 refused commands).
2. *A refused check tells the model to start a loop that is still running.* An inner stage's check is asked inside
   the stage's Until Loop, before the loop's own done, so the loop is still active when the check answers. Two
   replies on that path end "start the Until Loop again ... then submit done again": `shiploop_test_loop.verify`
   (the candidate run of an inner stage) and `shiploop_mutation.mutation_check` (no mutant killed). In the run the
   model did as told, the start was refused on the active receipt, and it took an extra turn to recover. The base
   run's reply already has the right form for a check: "Fix the tests ... and check again."

**A third place with the second defect, found today by reading, not by the voyage.**
`shiploop_navigator._step_proof_gate` (a step's Proof did not pass) builds "Start the Until Loop again with:
<start command>  (it replaces the receipt), then either ..." whatever `count` is, and `count` is False on a check.
It is the same defect on the same path, so it is fixed with the other two. Whether a check reaches it with the
restart text is the first thing the failing-first test shows; if it does not, this site is left as it is.

**History read first.**
- d72cb2128e84f1bc3a7d7027758c634cea9362e6 (2026-12-07 13:40, another session) appended the "Shape: ... (or `null`
  when none)" sentence as a two-line polish, for a finding that the packet named the mock's fields in prose only.
  Its message does not mention the checker. The contradiction is one day old and was released in 2.27.5.
- 3c904e64c2212d6d809c53aacaf34ded9fbd7d5a (2026-10-29) wrote the checker's rule: a case "may add mock", exactly the
  two texts. It has not changed since.
- d738804388a68a100a2dc9b4b0bba246fa44df22 (2026-10-10) wrote "start the Until Loop again with the packet's start
  command" for a refused done, when there was no separate check. 2403ee29d98626812d0646400b1525df4a71d55c
  (2026-10-10) wrote the mutation reply the same way.
- 5086baf688a611172003e0fac4417dba06bb4e0c (2026-10-28) and 8bf10c649711635fdcacd0bfad48ff5a39d1fc89 (2026-10-29)
  made the check its own verb, asked inside the loop ("an inner stage's loop must ask before its own done"), and
  gave the gates `count`. They changed the tail sentence ("This check does not count toward the refused runs") and
  gave the base run its own check wording; the candidate run's and the mutation check's instruction kept the
  restart. So the restart on a check is a leftover of that change, not a decision.

**Decisions** (routine: a choice between equivalent fixes; AGENTS.md).
- *Defect 1: the checker takes `"mock": null` as no mock.* A `null` is read exactly as a case with no `mock` key; a
  `mock` that is present and not `null` is held to the two texts as before. The packet's text is not changed.
  The other fix, taking "(or `null` when none)" out of the packet and saying "leave `mock` out", was weighed and
  not taken: it changes packet text again one day after it shipped, and a model that writes `null` from habit
  would still meet a refusal that does not say "leave it out". `null` carries no information, so accepting it
  loses nothing; the one reader of a stored case's mock (`shiploop_navigator`, where the cases are printed) already
  skips a mock that is not an object.
- *Defect 2: on a check, the reply never tells the model to start the loop.* When `count` is False, `verify` says
  "Fix the code (or a test, for an independent reason you record) and check again.", the mutation reply ends
  "... and check again.", each followed by the existing "This check does not count toward the refused runs."; the
  step-Proof reply uses its existing in-loop wording ("In the stage's Until Loop, either ...") with no start
  command. A refused `complete` (`count` True) keeps every reply byte for byte: there the loop has ended and the
  restart is right.
- *Not touched.* The Until Loop runtime under `skills/improve/runtime/until-loop/`. The run's start on the active
  receipt ended in `KeyError: 'done_argv'`; whether that came from the runtime or from the model's own reading of
  the receipt was not looked into, and it is listed for the owner, not fixed.

**Checks, registered per run; the deciding one first.**
1. *Failing first.* New hermetic tests are written before the fix and run on the tree as it is: (a) a done
   test-spec result whose cases carry `"mock": null` is refused today with "mock needs exactly simulates and
   plays"; (b) a refused `shiploop check` at an inner stage, a refused mutation check and (if reached) a refused
   step Proof on a check contain "the Until Loop again" today. Then the fix, and the same tests pass: `null`
   gives the same rows as no key, a malformed `mock` that is not `null` is still refused, no check reply names a
   loop start, and every `complete` reply is unchanged. This run decides whether there is a fix to ship.
2. *Only if 1 holds:* the quick tier once on the fixed tree (`test/run-all.sh --group quick --changed-from
   origin/main`). It decides whether the release is cut. A red suite is read against the tree before the change
   before any cause is written.
3. *No live build before the release.* Both defects are a script's reply to a given input; the hermetic tests give
   that input to the real checker and the real gates. A live run could only show that a model no longer meets
   them, and no result of it would change the decision to ship. The release therefore carries a `No-E2E-Round:`
   trailer on the fix's commit with this reason.

**Predictions for the first E2E round on the new version** (whoever runs it): refused commands whose reply holds
"mock needs exactly simulates and plays" for a `null` mock: 0 (1 check and 1 cascaded complete in the voyage's
second run); replies to `shiploop check` that hold "the Until Loop again": 0 (1 there).

### The new tests failed on today's tree for the stated reasons and pass on the fix; the fix is committed (2026-12-08, 15:40 PST). Status: firm for the hermetic tests; the quick tier is next

- **Who did what.** An Opus worker at xhigh wrote the tests first, ran them on the unchanged scripts, then made the
  fixes (the owner's rule for code changes). The main session read the whole diff and both outputs before the
  commit. Registered first: b7c5f3fc3c1c3436109dfbcd892d95d1d1c496e3 (15:18 PST).
- **Run 1, failing first** (15:26 PST, `fix-2026-12-08/red.txt`). Eleven new tests on the unchanged scripts: five
  failed, each for the stated reason, and six passed, as they should.
  - Failed: a `"mock": null` case through the shape check and through the real hand-off gate, both with
    "test_cases[0].mock needs exactly simulates and plays, each nonblank text"; and a real `shiploop check` asked from
    inside a started, still active loop for a failing candidate run, a mutation check with no mutant killed, and a
    failing step Proof, each reply holding "the Until Loop again".
  - Passed: the three pins of the reply to a refused `complete` (the full restart sentence, for the Proof with its
    exact start command); no `mock` key and a valid mock accepted; eight malformed mocks that are not `null`
    (`{}`, a string, `[]`, a list, one key alone, a blank `plays`, `False`, `0`) still refused with the same text; a
    stored `null` holds no placeholder and prints no mock line.
- **The third place is real.** A check from inside an active loop did get "Start the Until Loop again with: <the
  start command>" from `shiploop_navigator._step_proof_gate` on today's tree, so it is fixed with the other two.
- **The fix** (four scripts, 8 lines replaced by 15):
  - `shiploop_expectations.normalise_test_cases`: `if "mock" in entry` became `if entry.get("mock") is not None`. A
    `null` mock gives the row of a case with no `mock` key; anything else that is not the two texts gets the same
    refusal as before.
  - `shiploop_test_loop.verify`, an inner stage's candidate run, on a check: "Fix the code (or a test, for an
    independent reason you record) and check again. This check does not count toward the refused runs."
  - `shiploop_mutation.mutation_check`, no mutant killed, on a check: "... (a test that only loads the code asserts
    nothing), and check again. This check does not count toward the refused runs."
  - `shiploop_navigator._step_proof_gate`, on a check: its existing wording with no start command, "In the stage's
    Until Loop, either fix the work until the Proof passes ... and report done, or ... stop the loop blocked and
    report send-back ...".
  - Every reply to a refused `complete` is unchanged, and three tests now pin those sentences.
- **Run 1, on the fix** (15:38 PST, `fix-2026-12-08/green.txt`): 138 tests in four focused runs, all passed: 35 in
  `shiploop-handoff` (the mock, shape, gate and case-row classes), 2 in `shiploop-step-edges` (the fix-forward
  tests, which read cases through the same function), 8 in `shiploop-callback-contract` (the Proof and loop-route
  tests) and 93 in `shiploop-test-loop` (the check, mutation, Proof, refused-run and candidate tests, 526 s). No
  existing test pinned the old check wording, so none was changed.
- **Readers of a case's `mock` checked for `null`.** The accepted state stores the normalised rows, so a stored row
  never holds `"mock": null`. The placeholder gate walks normalised rows and skips `None` (a test shows it); the
  packet print is guarded by an object test (a test shows a `null` prints no line); `check_test_cases`, the coverage
  notices, the fix-forward comparison and six other readers do not read `mock`, or normalise first.
- **Lint** (`fix-2026-12-08/lint.txt`): `ruff check --select E9,F,B023` passes on the four scripts and on
  `test/shiploop-test-loop.test.py`; the four scripts parse as Python 3.9. `test/shiploop-handoff.test.py` has five
  B023 findings at lines 1583 to 1633 that are on the commit before this one too and not in the new lines.

**Seen on the check path and left as it is** (none names a loop start, so none is this defect): replies that say
"submit done again" on a check with no "check again" beside it, in `shiploop_test_loop.verify` (the document
rerun, and four replies of the outer stages), `shiploop_mutation.mutation_check` (survivors with no disposition)
and `shiploop_lint.gate` (report mode). And one small oddity: at an outer stage the reply for a command that
cannot be counted prints "Refused runs for this action so far: N+1" on a check, although a check does not count.
Listed for the owner, not changed; no run on record was read for what they cost.

### The quick tier on the fix passed; main moved under it, so the merged tree gets its own tier (2026-12-08, 16:03 PST). Status: firm for the hermetic tier

- **Run 2, the quick tier**, once, on the fix's commit 7f28662ccbb60cf65e55dfd4f3d32d30922d9d28:
  `test/run-all.sh --group quick --changed-from origin/main`, 15:42:59 to 16:01:13 PST. 37 suites selected (26 by
  the changed files, 11 always run), 37 passed, none failed; 1,089.8 s of wall time. Receipt:
  `docs/sail-shiploop-evidence/fix-2026-12-08/tier/quick-98d815/receipt.json`.
- **Suites that read the changed code and ran in full:** `shiploop-test-loop` (1,065.5 s; the candidate run, the
  mutation check, the step Proof, and six of the eleven new tests), `shiploop-handoff` (145.3 s; the other five
  new tests and the hand-off gate), `shiploop-navigator-contract` (340.9 s), `shiploop-lint` (190.9 s), `shiploop-guidance`,
  `shiploop-packet-bounds` and `shiploop-packet-completeness`.
- **Not in the tier's selection for these files**, said so the receipt is not read as more than it is:
  `shiploop-callback-contract`, `shiploop-step-edges`, `shiploop-loops`, `shiploop-workspace`, `shiploop-trace`,
  `shiploop-e2e-stages` and `test-groups`. What stands in for them: the focused run on the fix took the Proof and
  loop-route tests of `shiploop-callback-contract` (8) and the two fix-forward tests of `shiploop-step-edges`; and a
  search of every test file the tier did not run finds two lines that name a changed sentence, both on the
  `complete` path, which is unchanged (the Proof route's start command in `shiploop-callback-contract`, which was
  in the focused run, and "submit done again" in a release-verify reply in `shiploop-workspace`, a reply this change
  does not touch). No third run was added: CI's full group runs these suites on the pushed commit (the push's own
  checks add `test-groups`), and a red there is fixed forward.
- **The release rehearsal** (`scripts/release.py --dry-run`, 15:42 PST, on the fix's commit): ShipLoop 2.28.1 to
  2.28.2 from the one pending note, plugin shiploop 1.3.1 to 1.3.2, gemini-extension 6.3.1 to 6.3.2. The preflight
  takes the fix's `No-E2E-Round:` trailer: the fix is the only commit since the last release
  (b5208b57bf9c80abf22dce9395cf376f650bb788) that changes `skills/shiploop/` or `changes/shiploop/`.

**Then main moved, before the release was cut.** `git ls-remote` at 16:02 PST showed `main` at
76b75c8db3c76e56c1b98904d9f27307a2e0af07: another session published `release: shiploop 1.4.0, skill-craft 6.0.1,
rubric-eval 0.2.1, shiploop 2.29.0` at 15:48 PST, while this tier was running. It is that session's message-design
change (the plan's messaging and observability rows, followed into the design document): 267 files against the
common base, among them `shiploop_prompts.py`, `shiploop_concerns.py`, 11 lines of `shiploop_navigator.py` and
three test suites. So the tier above vouches for the fix on ShipLoop 2.28.1, not for the tree that would be
released, and the rehearsal's version numbers no longer hold.

**Decision, and the run it adds, registered before it runs.** The published main is merged into the work branch
(a merge, never a rebase). The preview is clean: one file was changed on both sides, `shiploop_navigator.py`, in
different functions (theirs prints the plan template's two concern lines and adds gate words; this fix is in
`_step_proof_gate`). Then the quick tier runs once more, on the merge commit, because no run has had both changes
together; it decides the release of the merged tree. A red suite there is read against the other session's own
tree before any cause is written. The release then becomes ShipLoop 2.29.1.

**Still not known, unchanged by this tier.** How a model behaves on the new replies: no build has run on this text.
The two predictions registered above are what the first E2E round on the released version counts.

### The quick tier on the merged tree passed; the release is cut (2026-12-08, 16:24 PST). Status: firm for the hermetic tier

- **The merge** (16:04 PST): f502e2fcc83af8ae13d55eb3a24e9ff252fd111a. Its parents are
  515db7fdee2cd48f2027a43907935452338acc3c (the first tier's record, on the fix) and
  76b75c8db3c76e56c1b98904d9f27307a2e0af07 (the published ShipLoop 2.29.0). No conflict. Against the published
  main the merged tree differs in this work's files only, and the four scripts by the fix's 15 added and 8 removed
  lines, as reviewed.
- **Run 3, the quick tier on the merge commit**, once (`test/run-all.sh --group quick --changed-from origin/main`),
  16:04:56 to 16:24:02 PST: 37 suites selected (26 by the changed files, 11 always run), 37 passed, none failed;
  1,141.6 s of wall time. In full among them: `shiploop-test-loop` (1,117.6 s), `shiploop-handoff` (159.9 s),
  `shiploop-navigator-contract` (364.0 s), `shiploop-lint` (207.3 s), `shiploop-guidance`,
  `shiploop-packet-bounds` and `shiploop-packet-completeness`. Receipt:
  `docs/sail-shiploop-evidence/fix-2026-12-08/tier/quick-d16f2e/receipt.json`. The selection is the same as the
  first tier's, so what that entry says the tier does not run holds here too; CI's full group on the pushed commit
  is the first full run of both changes together.
- **The release rehearsal on the merge commit** (16:04 PST): ShipLoop 2.29.0 to 2.29.1 from the one pending note,
  plugin shiploop 1.4.0 to 1.4.1, gemini-extension 6.4.0 to 6.4.1. The preflight takes the fix's `No-E2E-Round:`
  trailer: since the last release the fix is the only commit that changes `skills/shiploop/` or
  `changes/shiploop/`.
- **The remote** was read again at 16:24 PST and had not moved since the merge.

**Decision.** The release is cut and pushed now: the routine case in AGENTS.md (a release once the preflight and
the tier pass on a commit that fast-forwards `main`), for a fix the owner asked for in so many words.

**Still not known.** How a model behaves on the new replies; no build has run on this text. The two predictions
registered above are what the first E2E round on 2.29.1 counts.

### ShipLoop 2.29.1 is published and on every host; CI passed (2026-12-08, 16:53 PST). Status: firm

- **The release commit** is 48c86207367a9b54f41bb96e61c132070d5055b5, cut at 16:24 PST by
  `scripts/release.py` on top of the second tier's record (f05aa58b6ffa326bd7b59aa0845c871bba70c79b): ShipLoop
  2.29.0 to 2.29.1, plugin shiploop 1.4.0 to 1.4.1, gemini-extension 6.4.0 to 6.4.1; 22 files. Read before the
  push: the packaged scripts equal the source scripts, the four packaged scripts differ from 1.4.0 by the fix's 15
  added and 8 removed lines, and no pending note is left.
- **The push** (16:25:37 to 16:26:44 PST): seven checks passed (release boundary, plugin views, marketplace
  packages, `release-preflight` 27 tests, `shiploop-packet-bounds` 27, `shiploop-packet-completeness` 70,
  `test-groups` 78), then the fast-forward of `main`, then the GitHub releases `shiploop-v1.4.1` and
  `gemini-v6.4.1`. Receipt: `docs/sail-shiploop-evidence/fix-2026-12-08/release/push-receipt.json`; the checks'
  output: `release/push-checks.log.txt` beside it.
- **The hosts** (16:26:51 to 16:27:44 PST): `scripts/release-refresh.py` reported all five `ok`
  (`release/host-refresh.json`). Read back directly afterwards: Claude Code's copy of plugin 1.4.1 holds ShipLoop
  2.29.1, so do Codex's, Antigravity's and Grok's, and Cursor imports Claude Code's. In each, the check path of
  `shiploop_test_loop.py` now says "and check again" (the line the fix added). Codex keeps one folder per
  version and its refresh removed the older ones: 1.4.0 was put back from its release commit (225 files); 1.3.0
  and 1.3.1 were not. At 16:42 PST no running process named any plugin version folder, so no live run was using
  them.
- **CI on the release commit**: the workflow "CI", 16:26:38 to 16:51:35 PST, success
  (https://github.com/whichguy/skill-craft/actions/runs/48196057075). It is the first run of the full group on
  both changes together; the quick tier before the push had left out `shiploop-callback-contract`,
  `shiploop-step-edges`, `shiploop-loops` and others.
- **Main moved once more** at 16:30 PST: the other session committed its own release record
  (899d8c9f0598385fc8df30df9d105cd3b3399a54) on top of 2.29.1. This entry is committed on top of that.

**What is not shown.** No build has run on 2.29.1. The two predictions registered at 15:16 PST are what the first
E2E round on it counts: refused commands for a null mock, 0 (2 in the voyage's second run); `shiploop check`
replies that hold "the Until Loop again", 0 (1 there).

**Seen while fixing, and left alone** (no run on record was read for what they cost):
- check-path replies that still say only "submit done again": the document rerun and four outer-stage replies in
  `shiploop_test_loop` (`_place_reply`, `_copy_refusal`, the outer-source branch, `_explain`'s default-suite
  drift), `shiploop_mutation.mutation_check` when survivors have no disposition, and `shiploop_lint.gate` in
  report mode;
- an outer-stage reply prints "Refused runs for this action so far: N+1" on a check, which does not count;
- five `B023` lint findings in `test/shiploop-handoff.test.py` that were there before;
- the `KeyError: 'done_argv'` the voyage's model met in the Until Loop runtime, which this fix does not touch.

**Decision.** This piece of work is closed. The fix that came out of the voyage (2.28.1) and this one (2.29.1)
have had no build yet; the next E2E round is where both are counted.
