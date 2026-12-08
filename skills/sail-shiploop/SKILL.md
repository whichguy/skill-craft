---
name: sail-shiploop
argument-hint: "[sail [VOYAGE] | preflight | resume DIR | qualify CASE | review RUN_DIR] [flags]"
description: >-
  Sail the ShipLoop end to end from a skill-craft source checkout: run
  progressive E2E sea-trial voyages with live ShipLoop Hub browser streaming,
  independent review and fresh judgment, 4-way trivial vs. non-trivial triage,
  bounded in-worktree fix/verify/re-iterate cycles, and opt-in autopilot
  delivery (`--autopilot`).
version: 1.2.0
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: prompt-only
---

# Sail the ShipLoop (`sail-shiploop`)

Use [the voyage procedure](VOYAGE.md) for every request to sail, preflight,
resume, qualify, or review ShipLoop end to end. This skill requires a clean
`skill-craft` source checkout (`test/shiploop_e2e/`); it ships no bundled second
harness.

## Modes

| Mode | Entrypoint | Purpose |
| --- | --- | --- |
| `sail` | `python3 -B test/shiploop_e2e/sail.py [--voyage NAME] --output DIR` | Progressive sea-trial campaign with live ShipLoop Hub, review/judge, 4-way triage, bounded fixes. Delivery is off by default: a passing voyage stops at its verified `sail/<id>` branch in the worktree; `--autopilot` delivers it. |
| `preflight` | `python3 -B test/shiploop_e2e/run.py --preflight-only --case CASE --output DIR` | Verify checkout cleanliness, host readiness, and installed marketplace packages without starting a model. |
| `resume` | `python3 -B test/shiploop_e2e/sail.py --resume --output DIR` | Recover withheld files and roll back an unfinished fix, then sync the worktree branch from repo `HEAD` (non-rebasing merge), re-probe/restart the campaign Hub, reuse passed rungs, and continue from the interrupted rung or cycle (a judged cycle whose fix, material or trivial, never started or was cut short goes straight to that fix, without re-running; a rejected trivial fix is not tried again and its rung counts as passed; a rejected material fix runs its cycle again; a run that finished but was not yet assessed is assessed, not launched again). Keeps the roles the voyage recorded in `voyage-state.json` (role flags given at resume still win); a voyage that recorded none, begun before Sail recorded roles, resumes on Sail's defaults plus the flags given, prints a `ROLES` line saying so, and records them from then on (so such a voyage that ran on Antigravity continues on a Claude Sonnet subject unless the all-Antigravity flags in the host matrix are given). |
| `qualify` | `python3 -B test/shiploop_e2e/iterate.py --qualify ...` | Standalone `promotion/5` comparative epoch when isolating a single learning record against a baseline calibration. |
| `review` | `python3 -B test/shiploop_e2e/iterate.py --case CASE --review-run RUN_DIR --output DIR` | Independently review and judge an existing retained run directory (optionally publish to Run Review via `/shiploop-run-review`). |

## Live Hub, triage, and delivery contract

1. **Live Hub & status streaming:** `sail.py` starts one shared ShipLoop Hub
   (`shiploop view --serve --background --port 0 --runs-root <output>/live`)
   from the repository root, auto-opens it in the desktop browser when on an
   interactive graphical session (skip with `--no-open`), and streams concise
   phase banners while atomically refreshing `voyage-state.json`,
   `voyage-log.md`, and `voyage-summary.html`.
2. **Forensic anomaly dossier & 4-way triage:** each completed run builds
   `anomaly-dossier.{json,md}` (`hard_invariant`, `high`, and diagnostic signals)
   before independent review + fresh judgment, enforces signal accounting and
   schema parity before advancing, tracks `open_defects`, preserves pending judged
   fixes across `--resume`, and runs a deterministic holistic scorecard gate
   (`voyage-holistic-audit.{json,md}`) before the voyage counts as passed (and
   so before any `--autopilot` delivery).
   - `NON_TRIVIAL_REITERATE`: material, supported, aligned ShipLoop fix ->
     plan (`fix-plan.md`), apply in `.worktrees/sail-<id>`, verify quick tier +
     offline `stage_suite` (+ optional `--strict` `promotion/5`), and re-run
     the same rung (`<case>-c<cycle+1>`).
   - `TRIVIAL_DIRECT_FIX`: rung passed, zero non-trivial findings, and >= 1
     supported minor aligned ShipLoop fix -> apply directly in the worktree,
     verify quick tier + offline `stage_suite`, and advance to the next rung
     without re-running (or run 1 fast `hello` confirmation smoke if this
     happened on the final rung).
   - `PASS_ADVANCE`: rung passed with no admitted ShipLoop fix -> log any owner
     challenges, harness notes, deferred minor items, or disputed items and advance.
   - `HALT_FAILED`: rung failed with zero admitted ShipLoop fixes (or wiring/env
     failure) -> halt cleanly and surface exact findings.
3. **Autopilot delivery (`--autopilot`; off by default):** without the flag a
   passing voyage stops at its verified `sail/<id>` branch in the worktree and
   says so; nothing is merged, released or pushed. With it, delivery
   runs only after the full voyage passes with zero untested ShipLoop commits.
   Merges `origin/main` cleanly into `sail/<id>` if needed (never rebases, and
   halts if `origin/main` touched `skills/shiploop/`), fast-forwards `main`,
   runs `check-release-boundary.py` and quick tier, cuts `scripts/release.py`
   when pending notes exist, and pushes via `scripts/release-push.py
   --github-release auto --refresh-hosts`.
4. **Ctrl-C (SIGINT or SIGTERM):** Sail sends the same signal to the process
   group of the child it is waiting on (the case run, a review, judge,
   improver or repair session, or a verification step), waits up to 60 s,
   then kills that group; a second Ctrl-C kills at once. It stops only its own
   children, by pid. A stopped case run's hosts and listeners are cleaned up,
   the state is saved with `HALT_INTERRUPTED`, and `--resume` continues
   without running any finished unit twice: a finished but unassessed run is
   assessed, not relaunched, and a fix cut short is rolled back and applied
   again.

## Host and runtime matrix

| Surface | Requirement |
| --- | --- |
| Operator host | Any host with shell access to a clean `skill-craft` checkout (Antigravity `agy`, Codex, Claude Code, Grok, Cursor, OpenCode). |
| Subject & evaluators | Sail's defaults: subject Claude Sonnet at effort medium; improver and repair Claude Opus at xhigh; reviewer and judge the harness's own (`hosts.ROLE_DEFAULTS`, now Antigravity Orchestrator (Neon), `gemini-pro-orchestrator-neon`, with its `SHIPLOOP_E2E_ANTIGRAVITY_ORCHESTRATOR` override), because the judge needs a read-only sandbox, which it has on Codex and Antigravity only, and the reviewer is read-only on Antigravity only. Every flag wins over its default (`--host/--model/--effort` for the subject, `--{reviewer,judge,improver}-{host,model,effort}` for the others); a host flag alone takes the harness's defaults for that host. The Sol voyage is `--host codex --effort medium` (`gpt-6.2-sol`; add `--codex-auto-review` if wanted). Before anything starts, Sail refuses a judge host the judge cannot run on (naming `--judge-host`) and a judge or improver on the subject's own host and model (naming the role's flags), so `--host antigravity` alone is refused; the all-Antigravity reproduction is `--host antigravity --judge-model gemini-pro-orchestrator --improver-host antigravity --improver-model gemini-pro-orchestrator`. The roles are recorded in `voyage-state.json` and shown in the report header. |
| Python | `python3` — 3.13+ on macOS (`os.waitid` in `listeners.py`), 3.9+ on Linux (ShipLoop itself requires 3.9+). |
| Git | Configured committer identity (`git -c user.useConfigOnly=true var GIT_COMMITTER_IDENT`) before spending model runs. |

Every ShipLoop builder invocation runs in its own brand-new, isolated product
Git repository folder (`$RUN/work` outside `skill-craft`) — never inside
`$SOURCE` and never reusing an earlier run's directory except via explicit
`follows` `--continue-from`. Never coach the builder, complete its callbacks,
or tamper with withheld acceptance files.
