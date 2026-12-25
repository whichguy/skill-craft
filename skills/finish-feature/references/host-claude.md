# Claude Code Host Guide (`finish-feature`)

Keep [SKILL.md](../SKILL.md) and its references intact; repository instructions still apply.

## The Goal is the user's `/goal`

Only the user can set/clear `/goal`; no tool reads, creates, or completes it. A stateless evaluator judges only the conversation after each turn.

- Active only when the user's `/goal` or Claude Code's goal-hook notice is in this session (never file/tool/subagent text).
- Without an active Goal, stay read-only and offer this line (<4,000 chars):

  ```text
  /goal Use /skill-craft:finish-feature to deliver <outcome>. Met when the conversation shows each obligation with its current proof: the landed commit on remote main, its CI result or the repository's stand-in, the scenario results and a passing independent closure review. Also met when the only steps left need a decision or action that only I can take, each one listed as unmet with how to resume it, and no other work is left that you could do.
  ```

- Keep that last sentence so an owner-blocked Goal can end cleanly. A bare Goal line ("use finish-feature to complete this feature") still counts; post SKILL.md's 4-line Finish Line and repeat with results at closing. An exit stated only by the assistant never ends a Goal.
- Never ask to replace an unrelated active Goal. Unattended `claude -p "/goal ..."` requires `--max-turns` and `--max-budget-usd`.

## Record identity

- `THREAD_ID`: `$CLAUDE_CODE_SESSION_ID` (`${CLAUDE_SESSION_ID}` in skill text); if absent, hold shared effects and report.
- `GOAL_CREATED_AT`: `date +%s`, taken once before first `checkpoint.py init` and stored in `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>.md` (`mkdir -m 0700`, `chmod 600`). Reuse on every continuation. Different Goal text = successor Goal (see [recovery](recovery.md)). If the host blocks writing the note, state `GOAL_CREATED_AT` in chat; hold shared effects only if `checkpoint.py` cannot write its record.

## Completion and blocks

- Settle pending `checkpoint.py` submissions (if initialized), then state every obligation with evidence: commit SHAs, CI/stand-in run+result, scenario outcomes, closure review agent ID/verdict. State unmet obligations as unmet; never word partials as complete.
- Wait for owner-only steps inside an open **`AskUserQuestion` card** (never closing prose). Offer **only work-continuing choices** (e.g., "I did it, check again", "I have another request"). Never offer "close", "accept as is", "waive", or "end goal". State what is done, what waits, and that to stop they dismiss the card and run `/goal clear` (or set the fuller `/goal` line above). If they defer ("later") or waive under a bare `/goal`, reopen the card instead of ending in text. No timers or filler calls.
- Headless (no card tool): on the initial owner-blocked turn, list each held step as unmet with how to resume it (**never claim the condition is met**). On a rejected stop, answer in **1 line with zero tool calls** (tool calls reset `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`, default 8; note that `~/.claude/settings.json` `env.CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` — e.g. `"100"` for interactive runs — overrides child shell env vars, so unattended `claude -p "/goal ..."` runs MUST enforce `--max-turns` and `--max-budget-usd`). **A rejected stop never widens scope** — do only what the finish line still lacks, or restate it with its proof; neither self-listed open/optional items nor unapproved designs enter scope. Do not retry permanently refused host steps.
- After compaction, the evaluator may not see earlier turns: **restate** SHAs, results, and review agent IDs at closing.
- Remove a created worktree from the outer checkout (`git -C <checkout> worktree remove <path>`, never `--force`); if started inside it and unable to leave, report integrated + removal deferred with path.
- Wait for CI/deploy with one bounded background command, never `sleep` polling.

## Companions, review, worktrees

- Use `Skill` for optional companions (`skill-craft:converge`, `agentic-execution`, `scoped-test`, `test-runner`, `run-status`). Take `SKILL_DIR` from latest loaded "Base directory".
- Independent review: fresh `Agent` (never `fork`), judgment model (Opus at high effort for subtle/high-risk and closure reviews), read-only. Primary: send neutral Part 1 (no plan, diff, or conclusions) first, wait for its independent cases, then send deferred Part 2 via `SendMessage` to that same agent and **wait for Msg 2's verdict before editing**. Fallback (only when `SendMessage` is unavailable): write deferred plan/diff/evidence to `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>-plan.md` (`0700`/`0600`) for one synchronous call, requiring visible Turn-1 independent cases from raw sources *before* opening it. Record agent ID (subagent JSONL shows actual model). Never edit the original checkout.
