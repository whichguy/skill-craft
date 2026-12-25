# Refresher bindings by host

Every binding runs the same tick: `node <skill dir>/scripts/render.mjs <status file> --heartbeat`,
post the output as printed, and stop after a `DONE`, `FAILED`, or `— refresher stopping.`
board (`render.mjs` emits `— refresher stopping.` in the top banner when `WAITING` has
no `running[]` items or when no progress — status file, phases, running items, tailed logs,
start time, or file mtime — has moved for more than 60 minutes). `--heartbeat` prints
one line while nothing has changed (and a full board on any change, auto-stop, at least every
15 minutes, and always once the run is done), so a long run does not fill the
refresher's and its parent's context with the same board. Pick the first binding
your host supports.

**What a nested refresher costs (measured 2026-12-19, 325 status ticks).** The
refresher itself is cheap (about 1,000 output tokens a tick, on Haiku a few cents an
hour). The cost is the parent: each tick wakes an idle parent, which re-reads its
whole context (about 260,000 tokens) and replies with a sentence instead of staying
silent (94% of wakes). On a parent that is a large Opus session, that dwarfs the
refresher. A tick that carries a one-line heartbeat keeps the parent's growth small;
the terminal loop below costs the parent nothing.

## Display recovery

Give the single refresher the host's authorized publisher, plugin and skill identity,
the absolute status path and the tick command. Keep those instructions in the
session so losing the original install directory will not lose the procedure.

Only if an upgrade removed the renderer entrypoint itself **before any board output**,
the same running refresher may ask the host for its current enabled binding for
that exact identity. Require one trusted install, a compatible status format and
the original run still assigned to this refresher. Resolve `scripts/render.mjs`
inside that install. Never pick a cache directory by version, glob, status contents
or error text. Retry that tick once with the new path and otherwise identical
arguments. Keep using it after success. Preserve the status file and its `.last`
history. Only normal renderer bookkeeping may update `.last`. Honor DONE, FAILED, or `— refresher stopping.`
even on the retry, then stop.

On ambiguous ownership or binding, missing status, blank or invalid output,
missing imports, partial output, or a failed retry, report the display failure
and stop. An unavailable board can exit zero. Do not start a second refresher,
revive a stopped one, change trust, migrate checkpoints or resume the underlying
work. A terminal without a trusted resolver must stop visibly.

## Claude Code desktop app: a nested side session (preferred there)

- `start_session` with initiation `user_asked`, context `fresh`, a Haiku model
  (`claude-haiku-5-5`: it only runs the renderer and posts its output), effort `medium` (enough for Haiku to follow the tick task reliably, still cheap), `use_worktree: false` (it only reads), a name `status-<slug>` and
  a title such as "📊 Status: <run title>".
- Its prompt says in plain words: "Use the Skill tool to run the `loop` skill with
  args `3m <tick task>`". A `/loop 3m` prefix at the start of the prompt does not
  run: the app puts a Background block ahead of it.
- Include [display recovery](#display-recovery) in the tick task at launch.
  Run `node "<authorized skill dir>/scripts/render.mjs" "<status file>" --heartbeat`,
  then "post its output exactly as printed; add nothing else except one plain sentence
  above a board that shows a ⚠️; change nothing, commit nothing, message no one; after
  posting a DONE, FAILED, or `— refresher stopping.` board, stop the loop and end". One refresher per run: do
  not reuse a refresher for the next run (its context only grows).
- **Do not detach it.** A detached session moves to the top of the sidebar,
  unattached and uncorrelated with the chat that started it (owner decision,
  2026-12-18). Keep it nested, then `open_session_in` with target `split` so the
  board sits beside the chat; if that is refused, say once where to find it.
- The status chat is for display only; the parent does not need it. A linked session
  still notifies its parent at the end of each turn and no setting stops that, so each
  tick ends with the label `🖥️ status tick · display only · nothing for the parent to
  read or do` (the renderer prints it under `--heartbeat`). **Parent:** when the quoted
  output of a `<side-sessions-event>` ends with that label and shows no ⚠️ and no
  waiting-on-you item, end the turn at once with no tool calls and no text; do not
  summarise the board (before the label, parents replied with a sentence 94% of the
  time). Act only on a ⚠️ warning, or a waiting item you have not yet told the user.
- Check it at milestones with `get_session`. After its DONE board, archive it
  (`archive_session`), so finished refreshers do not pile up in the sidebar.

## Any host with a terminal the user can see: a model-free loop

Cheapest, and works everywhere (Claude Code CLI, Codex, Grok, Cursor, OpenCode,
Gemini CLI, Hermes). Open a Bash terminal tab or pane the user watches and run:

```sh
f="<status file>"; r="<skill dir>/scripts/render.mjs"
while :; do
  board=$(node "$r" "$f") || { echo "Renderer failed" >&2; break; }
  [[ "$board" == *$'\n### 🙋 Waiting on you\n\n- '* ]] || { echo "Board unavailable or incomplete" >&2; break; }
  case "${board%%$'\n'*}" in
    "## "*"  ·  🏁 DONE"|"## "*"  ·  💥 FAILED") printf '%s\n' "$board"; break ;;
    "## "*"  ·  🟢 RUNNING"|"## "*"  ·  🟡 WAITING ON YOU"|"## "*"  ·  🔴 BLOCKED")
      printf '%s\n' "$board"
      banner="${board%%$'\n### '*}"
      while IFS= read -r line; do
        case "$line" in
          "⏸️ **Waiting on you with nothing running — refresher stopping.** Restart once work resumes.") break 2 ;;
          "⚠️ **No progress seen for "*" (newest: "*") — refresher stopping.** Check the tails below and restart a refresher if work resumes.") break 2 ;;
        esac
      done <<< "$banner"
      ;;
    *) echo "Board unavailable or unexpected renderer output" >&2; break ;;
  esac
  sleep 180
done
```

Markdown shows as plain text there, which still reads well. Tell the user which
tab holds it.

## A host with scheduled self-check-ins only

Where the host can wake the session on a timer (`/loop`, a cron or wakeup tool),
use it only when the session runs on a small model: each tick costs a full turn
on the session's model. Otherwise prefer the terminal loop and render inline on
"status?".
