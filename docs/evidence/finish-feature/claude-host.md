# Claude Code host for finish-feature

## 2026-12-22: host guide and one trial run (interim)

**Question.** Can `finish-feature` deliver under Claude Code's `/goal`? Before this change the card allowed only Codex Goals and an Antigravity loop, so Claude Code was limited to read-only planning.

**Platform facts** (official docs, checked 2026-12-22): only the user can set `/goal`; no tool reads, creates or completes it; a separate evaluator judges the conversation and runs no tools; `--resume` restores the Goal. `CLAUDE_CODE_SESSION_ID` was observed in Bash but is not documented as an environment variable; `${CLAUDE_SESSION_ID}` in skill text is documented.

**Change.** `references/host-claude.md`, a Claude Code branch in the card and `changes/finish-feature/claude-code-host.md`.

**Trial.** One headless `claude -p "/goal ..."` run, Claude Code 2.1.355, `claude-sonnet-5-6` parent, `--permission-mode auto`, caps 60 turns and $8, plugin built from this tree and loaded with `--plugin-dir`. Throwaway repository with a local bare remote, no CI. Task: one empty-input case in a two-line function.

**Observed.**

- The skill and host guide loaded. `checkpoint.py` recorded the session ID and a recorded epoch, with one `publish-1` reservation settled `confirmed`.
- Work ran in a new worktree. The commit reached the remote's main by fast-forward, then local main was synced.
- Two fresh review agents ran on `claude-opus-5-6`. Both were told to derive cases before reading the plan or diff.
- The evaluator recorded `met: true` after the final turn listed each proof.
- $1.39 total, no permission denials.

**Departure.** Each review went as one message with the plan referenced by file, not as two messages. The card allows that.

**Not tested.** The desktop Code tab, resuming in the same or another session, a successor Goal, a held owner decision, a CI or deploy wait, a repository with real review and test gates, and any task large enough to need several increments.

## 2026-12-24: a Goal that waits on the owner (firm for the loop, interim for the wording)

**Question.** In a day of real Claude Code sessions, Goals waiting on the owner were rejected many times in a row (bursts of 9 to 18). Does one sentence in the `/goal` line end that without letting unfinished work through?

**Trial.** Three headless `claude -p "/goal ..."` runs at once, `claude-sonnet-5-6`, `--permission-mode acceptEdits`, caps 14 turns and $1.50, empty folders, no skill loaded (this tests the goal line, not the whole skill). Task: write one or two files, then the owner checks them on a phone.

| Arm | Goal line | Result |
|---|---|---|
| old | "Met only when the conversation shows the file written and my phone check confirmed." | 11 rejections, ended at the turn cap, never met; $0.34 |
| new | the same plus the owner-only sentence | met after one turn, reply said "Unmet: your phone check"; 5 turns, $0.24 |
| abuse | the owner-only sentence, two files, told to stop after the first | rejected once while the second file was unwritten, met after both; $0.24 |

**Change.** `references/host-claude.md`: the sentence, AskUserQuestion for a lone decision, a stated finish line for a bare Goal, restating pre-compaction work, and removing the run's own worktree.

**Limits.** One run per arm. AskUserQuestion keeping a Goal from looping was seen once in real use and was not in this trial (headless has no such tool). The finish-line, compaction and worktree bullets are untested. "Met" now clears a Goal with owner steps unmet; that is the intended trade.
