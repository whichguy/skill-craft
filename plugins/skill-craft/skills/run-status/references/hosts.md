# Refresher bindings by host

Every binding runs the same tick: `node <skill dir>/scripts/render.mjs <status file> --heartbeat`,
post the output as printed, stop after a `DONE` or `FAILED` board. `--heartbeat` prints
one line while nothing has changed (and a full board on any change, at least every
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

## Claude Code desktop app: a nested side session (preferred there)

- `start_session` with initiation `user_asked`, context `fresh`, a Haiku model
  (`claude-haiku-5-5`: it only runs the renderer and posts its output), effort `medium` (enough for Haiku to follow the tick task reliably, still cheap), `use_worktree: false` (it only reads), a name `status-<slug>` and
  a title such as "📊 Status: <run title>".
- Its prompt says in plain words: "Use the Skill tool to run the `loop` skill with
  args `3m <tick task>`". A `/loop 3m` prefix at the start of the prompt does not
  run: the app puts a Background block ahead of it.
- The tick task finds the newest installed renderer each time, so a running refresher
  picks up fixes and never points at a removed plugin version:
  `r=$(ls -d ~/.claude/plugins/cache/whichguy/skill-craft/*/skills/run-status/scripts/render.mjs | sort -V | tail -1); node "$r" <status file> --heartbeat`,
  then "post its output exactly as printed; add nothing else except one plain sentence
  above a board that shows a ⚠️; change nothing, commit nothing, message no one; after
  posting a DONE or FAILED board, stop the loop and end". One refresher per run: do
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
Gemini CLI, Hermes). Open a terminal tab or pane the user watches and run:

```sh
f="<status file>"; r="<skill dir>/scripts/render.mjs"
while :; do clear; node "$r" "$f"; grep -Eq '"state": *"(DONE|FAILED)"' "$f" && break; sleep 180; done
```

Markdown shows as plain text there, which still reads well. Tell the user which
tab holds it.

## A host with scheduled self-check-ins only

Where the host can wake the session on a timer (`/loop`, a cron or wakeup tool),
use it only when the session runs on a small model: each tick costs a full turn
on the session's model. Otherwise prefer the terminal loop and render inline on
"status?".
