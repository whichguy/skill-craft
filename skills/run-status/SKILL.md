---
name: run-status
description: >-
  Show a status board for any work that runs longer than about 2.5 minutes (a
  deploy, a test or build run, a migration, a research or review agent, a
  merge-and-test cycle), refreshed every 3 minutes: state badge, weighted
  progress bar, phase roadmap, ETA, what changed, what is running, what waits
  on the user, and log tails. Use when long work starts, or when the user asks
  for status, progress, completion, an ETA or "where are we".
version: 0.4.1
author: whichguy
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: script-backed
  hermes:
    category: software-development
    tags:
      - status
      - progress
      - long-running
      - portable-skill
---

# Run status board

A long run gets one status file, a renderer that turns it into a board, and a
cheap refresher that shows the board every 3 minutes.

**Core principle:** the main session writes facts into the status file at each
milestone. It never writes status prose. Something cheap renders and posts the
board: a small-model side session, or a terminal loop with no model at all.

**Threshold:** set it up as soon as you start anything you expect to take more
than 2.5 minutes, before you wait on it. Shorter work gets no board.

## The board

`node scripts/render.mjs <status.json>` (Node 18+, no dependencies) prints markdown:

- a header with the run's state badge (🟢 RUNNING, 🟡 WAITING ON YOU, 🔴 BLOCKED, 🏁 DONE, 💥 FAILED);
- a weighted progress bar with percent and a phase track (`✅━━✅━━🔄┄┄⏳`);
- when the run began, when it ended (DONE or FAILED), elapsed or total time, an ETA (the one you set, else the
  pace of phases that really ran, else their estimates, else none), how long ago the status file was updated, and 👀 last progress: how long ago anything last moved
  (the file, a phase's or running item's `updated`, or a tailed log's modification time) and which;
- a warning when a RUNNING run shows no progress for 10 minutes;
- 🗺️ **Roadmap**: every phase with its icon, its own mini bar while running, time taken or estimated, and a note;
- ✨ **Since last status**: phase changes since the previous board (diffed against `<status.json>.last`) plus your `recent` lines;
- ⚙️ **Running now**, 🙋 **Waiting on you** (says "Nothing" plainly when empty), 🔭 **Then**;
- 📜 the last lines of each log or agent transcript you list (a `.jsonl` transcript is cut to one line per message or tool call, never whole messages).

Render [references/example-status.json](references/example-status.json) with
`--now 2026-12-18T17:21:00Z --no-diff` to see one.

## Status file

Keep it outside any repository, so no checkout gets untracked files:
`${XDG_STATE_HOME:-$HOME/.local/state}/run-status/<slug>-<rand>.json`, written
with `umask 077`.

### Atomic updates with `scripts/status.mjs`

Prefer `node scripts/status.mjs` over ad-hoc `python3`/`jq` edits (creates new parent dirs with `0700`, writes status files atomically with `0600`, validates flags, supports `--help`, and replaces arrays on `--recent`, `--tail`, `--running`, and `--waiting`; `recent[]` capped at 6 entries):

```sh
node scripts/status.mjs init   <file> --title "..." --phases "Lock:1,Build:3,Verify:2" [--icon "🛰️"] [--summary "..."] [--eta <ISO>] [--tail <spec> ...]
node scripts/status.mjs phase  <file> "<name>" --status running|done|failed|pending|skipped [--progress 0.5] [--estimate <min>] [--detail "..."] [--recent "..."]
node scripts/status.mjs tick   <file> [--summary "..."] [--state RUNNING|WAITING|BLOCKED|DONE|FAILED] [--eta <ISO>] [--clear-eta] [--tail <spec> ...] [--clear-tails] [--recent "..."] [--waiting "..."] [--clear-waiting] [--running "..."] [--clear-running]
node scripts/status.mjs done   <file> [--state DONE|FAILED] [--summary "..."] [--complete-pending]
node scripts/status.mjs render <file> [--heartbeat] [--no-diff] [--now <ISO>]
node scripts/status.mjs clean  <file>
```

`--tail <spec>` accepts `/abs/path`, `label:/abs/path`, or either followed by `:<lines>` (positive integer `>= 1`). `--eta` requires a valid ISO-8601 timestamp (e.g. `2026-12-25T18:00:00Z`). On `done`, only `running` phases auto-close unless `--complete-pending` is passed.

Fields (all optional except `title`, `state`, `phases`):

| Field | Meaning |
|---|---|
| `title`, `icon` | What the run is, one emoji |
| `state` | `RUNNING`, `WAITING`, `BLOCKED`, `DONE` or `FAILED` |
| `started`, `updated`, `finished`, `eta` | ISO UTC times; `finished` is when the run ended (defaults to `updated` once DONE or FAILED); `eta` null lets the renderer estimate by pace |
| `summary` | One plain sentence on where it stands |
| `phases[]` | `name`, `status` (`done`, `running`, `pending`, `blocked`, `failed`, `skipped`), `started`, `finished`, `updated` (last progress on a running phase; defaults to the file's `updated`), `progress` (0–1, running only), `weight` (default 1; give long phases more), `estimate_minutes`, `detail` |
| `recent[]` | Facts learned since the last board (results, counts, failures) |
| `running[]` | `what`, `since`, `updated` (last progress seen), `where` (a host, environment or worktree name; no tokens, no internal agent ids) |
| `waiting_on_owner[]` | Each decision or action the user must take |
| `next[]` | What follows once the current phase ends |
| `tails[]` | `label`, `file` (absolute path to a log or agent output), `lines` (default 6) |

Never put tokens, credentials, session ids or private data in the file: the board quotes it.

## Steps

1. **Write the roadmap first.** Create the status file with every phase you
   plan, all `pending` except the one starting, and its `tails`. Rough weights
   matter more than precise ones: they drive the percent. List the whole run, including
   the last steps (merge, tests, push, release): a board at 100% that still says RUNNING
   means the roadmap left them out. Give a phase `started` when it begins and `finished`
   when it ends, at the real times; phases written all at once get no ETA.
2. **Start one refresher** right after the work starts, using the binding for
   your host in [references/hosts.md](references/hosts.md). Its job each tick:
   follow the [display recovery rules](references/hosts.md#display-recovery) if the renderer disappears after an upgrade. For a successful tick, post the renderer output exactly as printed, with at most one
   plain sentence above it when the board shows a ⚠️ warning (run it with
   `--heartbeat`: one line while nothing changed, and a closing display-only label
   that tells the parent session it has nothing to do); change nothing,
   commit nothing, message no one; stop after posting a `DONE`, `FAILED`, or
   `— refresher stopping.` board (emitted automatically when `WAITING` has nothing
   running or when no progress has been seen for more than 60 minutes).
3. **Keep the file true.** At each milestone (an agent reports, a phase ends, a
   job id appears, something needs the user) rewrite it: move phase statuses,
   update `progress`, `updated` (the file's, and the running phase's when it moved), `recent`, `running` and
   `waiting_on_owner`; stamp `finished` on each phase as it ends.
   When setting `state` to `WAITING` with no active background work, pass
   `--clear-running` so the refresher posts the waiting board once and stops.
   Replace `recent` each time; it is "since last board", not a log. Rewrite
   immediately when an agent reports, or the board shows stale work as running.
4. **When asked "status?" directly**, run the renderer yourself and paste the
   board in your reply. Do not start a refresher for a direct question.
5. **Check the refresher** at each milestone. When >2.5m work resumes after an
   automatic `WAITING`-idle or `>60m` dead-stale stop (`— refresher stopping.`),
   archive the stopped refresher and start a fresh one. If it stopped
   unexpectedly while the run was still actively progressing, tell the user
   rather than silently starting another; they may have stopped it on purpose.
6. **Finish.** Set `state` to `DONE` (or `FAILED`), mark every phase, fill
   `recent` with the outcome and `waiting_on_owner` with what is left. The
   refresher posts the final board and stops; archive the refresher once it has.
   Delete the status file and its `.last` file once the user has seen it.

## Common mistakes

| Mistake | Fix |
|---|---|
| Main session writes "deploy is 60% done…" prose | Update the file; the board is the status |
| One giant phase called "Deploy and test" | Split into phases the user recognises, with weights |
| File left at RUNNING after the work ended | Step 6; the stale warning flags it after 10 minutes |
| Status file inside the repository | Use the state directory above |
| Refresher never stops | Its task must say to stop after a DONE, FAILED, or `— refresher stopping.` board (`WAITING` idle / `>60m` dead-stale) |
| Refresher runs on the main session's model | Use Haiku (it only renders and posts), or the terminal loop |
| Refresher reused for the next run, or left running for hours | One per run; its context grows about 3,000 tokens a tick (one refresher ran 285 ticks and read 144 million cached tokens) |
| Phases backfilled with the same finish time | Stamp each phase when it really starts and ends, or the board shows no ETA |
| Roadmap ends before the merge and push | List every step, or the board shows 100% while RUNNING |
| Status file untouched while the run goes on (one sat 37 minutes at RUNNING) | Rewrite at each milestone; the ⚠️ mark fires after 10 minutes without progress |
