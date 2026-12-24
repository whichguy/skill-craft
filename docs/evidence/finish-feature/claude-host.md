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

## 2026-12-24: the same day, a Goal looped after the owner answered "later" (firm)

**Observed.** A real session on 6.4.3, goal "use finish-feature to finish this feature", had only an owner action left. It ended each turn in text for 18 hours: 1,267 rejected stops and 23 compactions, with no question card opened in that time. That user had raised `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` from 8 to 100. The cap fired twice at 101, and each tool call in between restarted its count.

**6.4.4 did not cover it.** It asked for a card when only a decision is left, but said nothing about what to do after an answer that leaves the step with the owner.

**Trial.** A harness drove `claude -p` over stream-json, `claude-sonnet-5-6`, `--setting-sources project,local`, empty folders, caps 14 turns and $1.00. The guide's "Completion and blocks" section was appended to the system prompt (the whole skill was not loaded). Goal line without the owner-only sentence: write a file, then a live check that needs a key only the owner can save. The harness answered the first card and held the second open for 40 seconds.

| Wording | Owner's answer | Runs | Result |
|---|---|---|---|
| 6.4.4 | "I'll add a key later" | 2 | 11 rejections each, ended at the turn cap |
| ask again when they defer | "I'll add a key later" | 3 | second card stayed open, 0 rejections |
| that plus "offer stop, then reply once with `/goal clear`" | "Stop here" | 1 | 11 rejections: a chosen stop is rejected like any other |
| defer rule, waiver choice | "Close without it" | 1 | 11 rejections: the Goal line required the check |
| **shipped:** open the card again whenever nothing is left and the Goal is unmet | "I'll add a key later" | 2 | second card open, 0 rejections |
| **shipped** | "Close without it" | 2 | second card open, 0 rejections, told the owner to type `/goal clear` |

**Limits.** One model, a tiny task, headless with a harness answering. Not tested: dismissing a card and typing `/goal clear` in the interactive app; a card left open for hours; `askUserQuestionTimeout` set to a value. A run without a card tool still loops until the host's cap.

## 2026-12-24: five changes from a second round over real sessions (6.4.5)

**Observed (interim).** Four read-only reviewers, 37 real sessions of the previous 24 hours. Recurring: the finish line was
rarely written in the conversation; the question card offered "close without it", which cannot end a Goal (one session
showed six cards in 16 minutes); the closing proof was redone when main moved (a three-test fix open after 31 hours); a
rejected stop pulled side findings into scope; serious faults were found after landing.

**Changes.** The closure review moves before the last landing and repairs return to it; later commits reopen only checks
whose inputs changed; no card choice closes or waives a Goal; a missing CI uses the repository's gate as the stand-in;
side findings and unapproved work are outside the finish line; the finish line is a four-line form posted before edits.
An independent Opus review of the first draft found six holes (an unreviewed "minor" fix could land; requested work
could be labelled away; a blocked note could lose `GOAL_CREATED_AT`); all were reworded.

**Trial, evaluator (firm for this model).** `claude -p "/goal ..."`, `claude-sonnet-5-6`, no skill, an unsatisfiable
owner-only live check. An exit sentence that the assistant itself wrote in the conversation did not end the Goal (2 of 2
runs where it was posted were still rejected). Only the `/goal` line can carry that exit. A stated scope boundary was
neither needed nor harmful: 3 runs with it and 3 without all ended with no rejection.

**Trial, whole skill (interim).** The skill copied into a throwaway repository with a local bare remote, project settings
only, a harness answering the first card ("close" when offered, else "later") and holding the second open.

| Skill | Runs | Card offered closing | Rejections after the answer | Finish-line form posted |
|---|---|---|---|---|
| 6.4.5 (Sonnet 2, Opus 1) | 3 | 3 of 3 | 1, 1, 56 | 0 of 3 |
| new, any wording (Sonnet 6, Opus 1) | 7 | 0 of 7 | 0 in every run | 0 of 7 |

Six new runs pushed to main; in each, the last review call came before the push. The seventh was held by a permissions
fault in the harness's repository and asked the owner.

**Not proven.** No trial run posted the finish line, with the instruction in the "Conclude" paragraph, as a form under
"Start and recover", or also at the top of the Claude guide (removed again). Real desktop sessions have posted one under
weaker wording; check them after release. Not tested: moving main, a rejection with side findings, Codex, Antigravity,
a repair returned to the closure reviewer.
