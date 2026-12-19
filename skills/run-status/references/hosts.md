# Refresher bindings by host

Every binding runs the same tick: `node <skill dir>/scripts/render.mjs <status file>`,
post the output as printed, stop after a `DONE` or `FAILED` board. Pick the first
binding your host supports.

## Claude Code desktop app: a nested side session (preferred there)

- `start_session` with initiation `user_asked`, context `fresh`, a Haiku model
  (`claude-haiku-5-5`: it only runs the renderer and posts its output), effort `medium` (enough for Haiku to follow the tick task reliably, still cheap), `use_worktree: false` (it only reads), a name `status-<slug>` and
  a title such as "📊 Status: <run title>".
- Its prompt says in plain words: "Use the Skill tool to run the `loop` skill with
  args `3m <tick task>`". A `/loop 3m` prefix at the start of the prompt does not
  run: the app puts a Background block ahead of it.
- **Do not detach it.** A detached session moves to the top of the sidebar,
  unattached and uncorrelated with the chat that started it (owner decision,
  2026-12-18). Keep it nested, then `open_session_in` with target `split` so the
  board sits beside the chat; if that is refused, say once where to find it.
- A linked session notifies its parent at the end of each turn. When a
  `<side-sessions-event>` turn carries only a status tick, end it at once with no
  tool calls and no text. Act on a tick only when the board shows a ⚠️ warning or
  a state that needs you.
- Check it at milestones with `get_session`.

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
