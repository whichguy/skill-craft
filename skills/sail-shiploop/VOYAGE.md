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

Launch a voyage with live ShipLoop Hub browser streaming and `--autopilot`
delivery (pass `--worktree-only` to stop on the verified branch without merging,
releasing, or pushing):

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
- `--resume` with the same `--output "$CAMPAIGN"` to sync the worktree branch
  from repo `HEAD` (via non-rebasing merge) first, restore any withheld files,
  re-probe/restart the Hub, apply any unapplied judged pending fix (or resolve it
  from synced `main`) before re-running, reuse passed rungs, and resume cleanly.
- Forensic anomaly dossier & holistic scorecard: every run generates
  `anomaly-dossier.{json,md}` (outside `work/` and `selected_run`) handed to the
  reviewer/judge for explicit accounting, while voyage completion runs a
  deterministic holistic scorecard + open-defect gate (`voyage-holistic-audit.*`)
  before `--autopilot`.
- `--delegation inline|agents|ask-agent`, `--planning-review stage|none`,
  `--host`, `--model`, `--effort`, and per-role `--reviewer-*`, `--judge-*`,
  `--improver-*` overrides.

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
   `assessment_id`s), then ingests discoveries into
   `test/shiploop_e2e/learning-records.jsonl` and commits `LEARNINGS.md` plus a
   unique per-cycle export `test/shiploop_e2e/evidence/<run_key>-c<cycle>-<sha>.json`.
4. **4-way triage & bounded repair:**
   - `NON_TRIVIAL_REITERATE`: writes `<stage>/fix-plan.md`, applies the fix in
     the worktree under `boundary.withheld()`, verifies `quick` tier +
     `stage_suite` `verify`/`render` (with at most 1 repair pass if red),
     optionally runs `--strict` `promotion/5`, and re-runs `<case>-c<cycle+1>`.
   - `TRIVIAL_DIRECT_FIX`: applies supported minor fix on a passing rung,
     verifies `quick` tier + `stage_suite` `verify`/`render`, and advances
     without re-running the rung (or runs 1 fast `hello` confirmation smoke +
     `LEARNINGS.md` commit if this occurred on the final rung).
   - `PASS_ADVANCE`: records any owner challenges, harness observations, or
     disputed items and moves to the next rung.
   - `HALT_FAILED`: stops cleanly and reports failing checks + owner/harness
     findings.
   - On red verification or boundary violation, `sail.py` pins the rejected
     commit at `refs/shiploop-sail/<campaign>/<case>-c<cycle>`, saves
     `rejected.patch`, restores withheld files, resets the worktree to the
     pre-fix SHA, logs `rejected_at_purpose`, commits a terminal `LEARNINGS.md`
     entry, and halts cleanly.
5. **Autopilot delivery (`--autopilot`):** once all rungs pass with no unverified
   final edits, `sail.py` verifies a clean root `main`, merges `origin/main` into
   `sail/<id>` if non-conflicting and outside `skills/shiploop/`, fast-forwards
   `main`, checks `check-release-boundary.py` and `quick` tier, cuts
   `scripts/release.py` when pending change notes exist, and runs
   `scripts/release-push.py --github-release auto --refresh-hosts`. If
   `release-refresh.py` is blocked by an active host session lock after a
   successful push and GitHub Release, `sail.py` reports the push as succeeded
   and prints the exact `python3 scripts/release-refresh.py` follow-up command.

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
