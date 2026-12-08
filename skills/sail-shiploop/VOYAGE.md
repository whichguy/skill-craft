# Sail the ShipLoop (`VOYAGE.md`)

This procedure drives the single E2E harness under `$SOURCE/test/shiploop_e2e/`
via `sail.py` (with `ladder.py`, `run.py`, `stage_suite/stages.py`, and
`iterate.py --qualify` in their exact supporting roles).

## Prerequisites and checkout binding

1. Resolve `$SOURCE` to a clean `skill-craft` Git checkout on `main` (or the
   requested base branch). Keep raw campaign outputs (`$CAMPAIGN`) outside
   `$SOURCE` — `sail.py` creates its isolated campaign worktree at
   `$SOURCE/.worktrees/sail-<id>` (branch `sail/<id>`).
2. Verify the local environment before spending model time:

   ```sh
   python3 -c 'import os, sys; assert sys.platform != "darwin" or hasattr(os, "waitid"), "macOS needs Python 3.13+"'
   git -C "$SOURCE" -c user.useConfigOnly=true var GIT_COMMITTER_IDENT
   ```

3. Read the relevant recent Git commit messages and
   `test/shiploop_e2e/LEARNINGS.md` before manual interventions so prior
   decisions, rejected candidates, and owner choices carry forward.

## Sea-trial voyages (`sail.py`)

List available voyages (`test/shiploop_e2e/sail_lib/voyages.json`):

```sh
python3 -B "$SOURCE/test/shiploop_e2e/sail.py" --list-voyages
```

| Voyage | Progressive Rungs (serial) | Purpose |
| --- | --- | --- |
| `voyage` *(default)* | `hello` *(auto-Hub gate)* -> `battleship` -> `checkers` | Default local sea trial (`simple -> games`): auto-Hub smoke gate -> interactive web games with mutation + held-out acceptance. |
| `cloudybot-voyage` | `hello` *(auto-Hub gate)* -> `battleship` -> `checkers` -> `cloudybot` *(hosted, org `de`)* | Full progressive sea trial (`simple -> games -> CloudyBot`); runs Salesforce org `de` preflight before Rung 1. |
| `brownfield-voyage` | `hello` *(auto-Hub gate)* -> `ticket-import` -> `user-listing` -> `user-roles` | Focused brownfield & follow-on continuity shakedown. |
| `deep-voyage` | `hello` *(auto-Hub gate)* -> `csv-report` -> `seat-reservations` -> `battleship` -> `battleship-scoring` -> `checkers` -> `ticket-import` -> `user-listing` -> `user-roles` -> `roundtable` -> `roundtable-rooms` | Extended multi-chain endurance voyage. |

Launch a voyage with live ShipLoop Hub browser streaming. Delivery is off by
default: a passing voyage stops on its verified `sail/<id>` branch without
merging, releasing, or pushing. Add `--autopilot` to deliver it:

```sh
python3 -B "$SOURCE/test/shiploop_e2e/sail.py" \
  --voyage voyage --output "$CAMPAIGN"
```

Useful campaign flags:
- `--suite NAME` or `--cases a,b,c` to run an existing `suites.json` suite or
  explicit local cases through the `sail.py` triage/fix/delivery engine.
- `--voyage cloudybot-voyage` runs `simple -> games -> cloudybot` directly, or pass
  `--include-hosted cloudybot` to append a hosted-platform sea trial to any
  other voyage, suite, or `--cases` selection (runs `--preflight-only` before
  Rung 1 so missing platform creds fail immediately).
- `--source auto|checkout|marketplace` (`auto` checks checkout vs. installed
  host builds and chooses appropriately).
- `--open` / `--no-open` and `--keep-viewer` to control browser auto-opening and
  keeping the Campaign Hub server alive after completion.
- `--max-cycles-per-rung N` (default `100`) and `--max-total-fixes N` (default
  `500`) as infinite-loop safety caps on re-iteration loops.
- `--strict` with `--calibration FILE` (or `--attempts N --tolerance T` and
  optional `--generality-case CASE`) to gate non-trivial fixes through
  `promotion/5` comparative qualification before re-running the rung.
- `--resume` with the same `--output "$CAMPAIGN"` restores withheld files,
  rolls back a fix that never finished, merges repo `HEAD` into the worktree
  branch (no rebase), re-probes or restarts the Hub, reuses passed rungs, and
  continues the stopped rung. A cycle that was run and judged but whose
  admitted fix never started (or was rolled back after interruption) goes
  straight to that fix from its recorded findings (or resolves via synced
  `main`) without re-running the cycle; a run that finished but was not yet
  assessed is assessed, not launched again. It keeps the roles the voyage
  recorded (role flags given at resume still win); a voyage that recorded none
  resumes on Sail's defaults plus the flags given, says so in a `ROLES` line,
  and records them from then on. See [When a voyage halts](#when-a-voyage-halts).
- Forensic anomaly dossier & holistic scorecard: every run generates
  `anomaly-dossier.{json,md}` (outside `work/` and `selected_run`) handed to the
  reviewer, whose accounting of each signal `sail.py` checks before the judge
  runs, while voyage completion runs a
  deterministic holistic scorecard + open-defect gate (`voyage-holistic-audit.*`)
  before the voyage counts as passed (and so before any `--autopilot` delivery).
- `--delegation inline|agents|ask-agent`, `--planning-review stage|none`.
- Roles. Sail's defaults: subject Claude Sonnet at effort medium; improver
  and repair Claude Opus at xhigh; reviewer and judge the harness's own
  (`hosts.ROLE_DEFAULTS`, now Antigravity Orchestrator (Neon)), because the
  judge needs a read-only sandbox, which it has on Codex and Antigravity only,
  and the reviewer is read-only on Antigravity only. `--host`, `--model`,
  `--effort` set the subject and `--{reviewer,judge,improver}-{host,model,effort}`
  the others; every flag wins over its default, and a host flag alone takes the
  harness's defaults for that host. The Sol voyage is
  `--host codex --effort medium`. Before anything starts, Sail refuses a judge
  host the judge cannot run on (naming `--judge-host`) and a judge or improver
  on the subject's own host and model (naming the role's flags), so
  `--host antigravity` alone is refused; reproduce an all-Antigravity voyage
  with `--host antigravity --judge-model gemini-pro-orchestrator
  --improver-host antigravity --improver-model gemini-pro-orchestrator`. The
  roles are recorded in `voyage-state.json`, printed in a `ROLES` line, and
  shown in the report header.

## Standalone supporting commands

### Standalone preflight

```sh
python3 -B "$SOURCE/test/shiploop_e2e/run.py" \
  --preflight-only --case "$CASE" --source marketplace \
  --output "$PREFLIGHT"
```

### Non-self-healing ladder (`ladder.py`)

Use `ladder.py` when you only want a sequential multi-rung validation pass
without automatic review, judging, worktree fixing, or autopilot release:

```sh
python3 -B "$SOURCE/test/shiploop_e2e/ladder.py" \
  --suite release-ladder --output "$LADDER_OUT"
```

### Fast single-stage pre-screen (`stage_suite`)

`sail.py` runs `stage_suite` `verify` (T0) and `render` (T1) automatically after
every worktree fix. To pre-screen a single stage manually:

```sh
python3 -B "$SOURCE/test/shiploop_e2e/stage_suite/stages.py" list
python3 -B "$SOURCE/test/shiploop_e2e/stage_suite/stages.py" verify
python3 -B "$SOURCE/test/shiploop_e2e/stage_suite/stages.py" render
python3 -B "$SOURCE/test/shiploop_e2e/stage_suite/stages.py" live <selector> --samples 1
```

### Standalone qualification & review (`iterate.py`)

```sh
python3 -B "$SOURCE/test/shiploop_e2e/iterate.py" \
  --case "$CASE" --review-run "$RUN" --output "$ASSESSMENT"

python3 -B "$SOURCE/test/shiploop_e2e/iterate.py" \
  --qualify --iterations 1 --case "$CASE" --record "$RECORD_ID" \
  --attempts 3 --tolerance 0.25 --parallel 1 --output "$CYCLE"
```

After any run, `$RUN/review-export/` holds `review-export.json` and
`run-review.html`; publishing to the shared Run Review page via
`/shiploop-run-review` is optional.

## What `sail.py` does automatically per rung

1. **Flat Hub layout:** launches `run.py` under `<output>/live/<case>-c<cycle>`
   (with `--continue-from` pointing to the passing predecessor run dir for
   `follows` cases) so the Campaign Hub discovers every attempt live.
2. **Wiring guard:** checks `invoked.pass` and `plugin.pass` before blaming
   ShipLoop. An unreached skill or wrong plugin halts immediately.
3. **Independent review & fresh judgment:** runs `review.review()` and
   `judge.judge()` (retrying transient invalid outputs up to 3 times with fresh
   `assessment_id`s), then records every finding in
   `test/shiploop_e2e/learning-records.jsonl` and commits `LEARNINGS.md` plus a
   unique per-cycle export `test/shiploop_e2e/evidence/<run_key>-c<cycle>-<sha>.json`.
4. **3-way triage & the fix rule:** a fix starts only for a material, supported,
   aligned ShipLoop finding whose `symptom` counts above zero on the run that
   raised it. The symptom is a dossier signal (`{"signal": "SIG-..."}`, counted
   as that signal's count) or a text of ShipLoop's own trace
   (`{"trace": "..."}`, counted as the lines of the run's `trace.jsonl` that
   hold it). A minor finding, and a material one with no count (no symptom, an
   unknown signal, or zero on that run), is recorded in the ledger (`deferred`,
   with the reason) and in the voyage report, and starts no fix.
   - `NON_TRIVIAL_REITERATE`: writes `<stage>/fix-plan.md`, applies the fix in
     the worktree under `boundary.withheld()`, verifies `quick` tier +
     `stage_suite` `verify`/`render` (a step that fails is run once more before
     the verification counts as red, and the fix record says when a step passed
     only then; at most 1 repair pass if still red), optionally runs `--strict`
     `promotion/5`, and re-runs `<case>-c<cycle+1>`.
   - That next run counts each fixed finding's symptom again: `gone` (the run
     finished and the count is 0) sets its defect and its learning record
     `verified`; `came back` (count above 0) and `not reached` (the run did not
     finish or yielded no count) leave both open, so the closing audit holds
     the voyage (`HALT_HOLISTIC_FINDINGS`). The ledger gets a `measured` row
     (fix commit, result, count before and after). The reviewer sees the record
     until its result is `gone`. The voyage reports show both counts, the
     reason if a count is unavailable, and the fix attempts.
   - `PASS_ADVANCE`: the run passed with no counted material finding: records
     owner challenges, harness observations, minor and uncounted findings, and
     disputed items, and moves to the next rung.
   - `HALT_FAILED`: the run failed with no counted material finding: stops
     cleanly and reports failing checks + owner/harness findings.
   - On a rejected fix (scope, boundary, missing plan or change note, red
     verification, or a `--strict` drop), `sail.py` pins the rejected commit at
     `refs/shiploop-sail/<campaign>/<case>-c<cycle>`, saves `rejected.patch`,
     restores withheld files, resets the worktree to the pre-fix SHA, logs
     `rejected_at_purpose` on the fixed findings' records, and commits a
     `LEARNINGS.md` entry. If the rung's run passed, the defect is recorded
     `fix_rejected` and the voyage sails on in the same process (a
     `FIX_REJECTED` banner); if it did not pass, the voyage halts
     (`HALT_VERIFICATION_RED`).
   - When the last rung has passed while a ShipLoop change merged from `main` by
     a resume is still untested by a run (its rung's fix was rejected after the
     merge), `sail.py` runs 1 fast `hello` confirmation smoke + `LEARNINGS.md`
     commit before the closing audit.
5. **Autopilot delivery (`--autopilot`; off by default):** without the flag a
   passing voyage ends on its verified `sail/<id>` branch and says so. With it,
   once all rungs pass with no unverified final edits, `sail.py` verifies a clean root `main`, merges `origin/main` into
   `sail/<id>` if non-conflicting and outside `skills/shiploop/`, fast-forwards
   `main`, checks `check-release-boundary.py` and `quick` tier, cuts
   `scripts/release.py` when pending change notes exist, and runs
   `scripts/release-push.py --github-release auto --refresh-hosts`. If
   `release-refresh.py` is blocked by an active host session lock after a
   successful push and GitHub Release, `sail.py` reports the push as succeeded
   and prints the exact `python3 scripts/release-refresh.py` follow-up command.

## When a voyage halts

`voyage-state.json` holds the status and `stop_reason`. It is written after each
judged cycle, finished fix and passed rung, so a kill between them repeats none,
and each fix keeps every verification and improver or repair session it took.
`voyage-log.md` and `voyage-summary.html` list every attempt. A cycle is one run of a rung
(`live/<case>-c<n>`) with its review, judgment and fix. When `--resume` runs a
cycle again, it first moves the old folder to `live/<case>-c<n>.failed-<time>`.

Rejected and interrupted work is kept, never deleted:
- A rejected fix: commit pinned at `refs/shiploop-sail/<campaign>/<case>-c<n>`,
  diff in `stages/<case>-c<n>/nontrivial-fix/rejected.patch`, and a
  rollback entry committed to `LEARNINGS.md` that says whether the fix needed a
  repair and how many verifications it took.
- An interrupted fix: before each fix `sail.py` records it as in progress with
  its pre-fix commit. If the process dies, raises or is stopped by Ctrl-C
  during the fix, the next
  `--resume` pins any improver commit at
  `refs/shiploop-sail/<campaign>/<case>-interrupted-c<n>`, saves the diff and
  the dead session's stage under `stages/<case>-c<n>/interrupted-fix/`, resets
  the worktree to the pre-fix commit, and only then merges repo `HEAD`.

Ctrl-C (SIGINT) or SIGTERM: `sail.py` sends the same signal to the process
group of the child it is waiting on (the case run, a review, judge, improver
or repair session, or a verification step), waits up to 60 s, then kills that
group; a second Ctrl-C kills at once. It stops only its own children, by pid.
For a stopped case run it then runs `lifecycle.py cleanup` and reaps the run's
listeners, printing a `CLEANUP` line for each, and a `STOPPED` line names the
groups signalled and killed. The state is saved with `HALT_INTERRUPTED`.

| Status | What it means | What `--resume` does |
| --- | --- | --- |
| `HALT_INTERRUPTED` | A signal (Ctrl-C, SIGTERM) arrived; the running child was stopped as described above and no new unit started. | Continues the stopped rung without running a finished unit twice: a run that finished but was not assessed is assessed, not launched again; a judged cycle whose admitted fix had not started, or was cut short and rolled back, goes straight to that fix; a run cut short runs again. |
| `HALT_ERROR` | An unexpected exception; `stop_reason` names it. | Same as `HALT_INTERRUPTED`; a cycle the error cut short runs again. |
| `HALT_MAX_CYCLES` | A cycle had material findings to fix, but the rung reached `--max-cycles-per-rung`. | Fixes those recorded findings without running the cycle again, if the cap is now higher; otherwise halts again. |
| `HALT_MAX_TOTAL_FIXES` | The voyage reached `--max-total-fixes` before a fix. | Fixes the recorded pending findings without running the cycle again, if `--max-total-fixes` is now higher; otherwise halts again. |
| `HALT_VERIFICATION_RED` | A fix was rejected (scope, boundary, missing plan or change note, red verification, or a `--strict` drop) on a rung whose run did not pass, and the worktree reset. A fix rejected on a rung whose run passed does not halt: it is rolled back and recorded, and the voyage sails on. | Runs the same cycle again. |
| `HALT_NO_COMMIT` | The improver made no commit for a material fix. | Runs the same cycle again (unless a resume sync from `main` already updated `skills/shiploop/`, which records `resolved_by_sync` and re-runs the rung to confirm). |
| `HALT_ASSESSMENT_INVALID` | Review or judgment stayed invalid after 3 tries. | Runs the same cycle again (run, review and judgment). |
| `HALT_ENV_WIRING` | The run did not reach the skill or loaded the wrong plugin (`invoked` or `plugin` check failed); ShipLoop is not blamed. | Runs the same cycle again; fix the host or plugin wiring first. |
| `HALT_FAILED` | The run failed and review admitted no ShipLoop fix (no material finding whose symptom counts). | Runs the same cycle again. |
| `HALT_MISSING_PREDECESSOR` | A `follows` rung's predecessor run has no `work/.git` (for example after `lifecycle.py dispose`). | Runs the predecessor rung again first, then this rung. |
| `HALT_SYNC_CONFLICT` | `--resume` could not merge repo `HEAD` into `sail/<id>`: a conflict (merge aborted) or uncommitted tracked changes in the worktree. | Tries the merge again and halts again until it succeeds; resolve it in the campaign worktree. |
| `HALT_DIRTY_WORKTREE_RESUME` | Before applying a pending fix on `--resume`, the campaign worktree `HEAD` differed from `pre_fix_sha` without a merge from `main`. | Halts until the unexpected worktree commit state is reconciled. |
| `HALT_CONFIRMATION_FAILED` | The `hello` confirmation smoke, run because a ShipLoop change merged by a resume was untested when the last rung passed, failed or did not triage `PASS_ADVANCE`. | Reuses the passed rungs and runs the smoke again. |
| `HALT_HOLISTIC_FINDINGS` | The pre-delivery holistic audit (one row per cycle of every rung) found unresolved `open_defects` (open, fixed but not counted again, `came back` or `not reached`; `verified` and `fix_rejected` are settled) or unresolved hard-invariant signals on a rung's last cycle. | Re-runs from the unresolved state once addressed, before `--autopilot`. |
| `HALT_DELIVERY_BLOCKED` | Autopilot delivery stopped; `stop_reason` says why. | Reuses the passed rungs and runs delivery again. |
| `PUSHED_REFRESH_DEFERRED` | Pushed to `main`; the host refresh was blocked (for example by an active host session lock). | Not needed: run the printed `python3 scripts/release-refresh.py`. A resume would merge repo `HEAD` and run delivery again. |
| `RUNNING` | The process was killed before it could write a halt (check that no `sail.py` still runs on this campaign). | Same as `HALT_ERROR`. |

## Retention hygiene

Keep raw run folders outside the checkout:
- `python3 -B "$SOURCE/test/shiploop_e2e/lifecycle.py" cleanup "$RUN"` — stop
  orphaned process groups left by interrupted runs (idempotent).
- `python3 -B "$SOURCE/test/shiploop_e2e/lifecycle.py" dispose "$RUN"` — remove
  heavy subdirectories (`work/`, `home/`, `build/`, `quality/`) after evidence
  is committed while keeping logs and receipts.
- `python3 -B "$SOURCE/test/shiploop_e2e/lifecycle.py" prune "$RUN_ROOT" --older-than-days 7 [--apply]`
  — dry-run by default; pass `--apply` to dispose old finished runs.

Never delete another session's runs, worktrees, or branches without explicit
owner authorization.
