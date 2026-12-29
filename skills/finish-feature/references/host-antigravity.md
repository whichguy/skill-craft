# Antigravity Host Guide (`finish-feature`)

Use this guide when running `finish-feature` inside **Google Antigravity** (`agy`). Keep the main [SKILL.md](../SKILL.md) procedures and [recovery](recovery.md), [iteration](iteration.md), and [contrarian-review](contrarian-review.md) rules intact.

## Package binding

Set `SKILL_DIR` to the absolute directory of the loaded skill. Verify Node and the required hooks before execution. Installing this skill does not register or trust hooks. If missing, report the gap and stop before shared effects.

## Invocation and Goal loop lifecycle

Antigravity does not expose `get_goal` or `update_goal` tools; `/goal` is a user-only chat command, and `~/.gemini/config/hooks.json` (`finish-feature-loop`) pairs `PreInvocation` and `Stop` hooks with `scripts/agy-goal-state.mjs` so continuation works reliably:

- **Direct invocation:** `/finish-feature <outcome>`, `/skill-craft:finish-feature <outcome>`, `/shape-and-ship <outcome>`, or `/skill-craft:shape-and-ship <outcome>` (or bare `/finish-feature` mid-conversation to finish active work).
- **Combined with `/goal`:** `/goal Use /skill-craft:finish-feature to deliver <outcome> for <users>. ...` or `/goal Use /skill-craft:shape-and-ship to deliver <outcome> for <users>. ...`
- **Question Cards auto-resume:** When the loop is `paused` for a `needs-owner` card and the user submits a `Question Cards · qc-...` reply, `PreInvocation` automatically resumes the loop (`status: active`, clearing `pauseReason`) so execution continues through remaining open items.
- **Read-only planning or advice alone:** If the `PreInvocation` hook auto-armed a loop on a read-only planning/advice prompt, immediately cancel it before replying:
  ```sh
  node "$SKILL_DIR/scripts/agy-goal-state.mjs" cancel
  ```

### CLI commands (`agy-goal-state.mjs`)

`ANTIGRAVITY_CONVERSATION_ID` is normally present in the environment; pass `--conversation <id>` if needed.

```sh
# Inspect current Goal state (returns conversationId and createdAtEpoch)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" status

# Arm or sync the exact synthesized objective (idempotent if active)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" start --objective "<objective>"

# Start a fresh successor Goal only after following references/recovery.md handoff rules
node "$SKILL_DIR/scripts/agy-goal-state.mjs" start --reset --objective "<objective>"

# Record milestone checkpoints (resets fast-stall counter and survives /compact)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" checkpoint \
  --worktree "<path>" \
  --starting-checkout "<repo-path>" \
  --target-ref "origin/main" \
  --plan "<plan-path>" \
  --note "<run-ledger-path>" \
  --handoff "<what is done and next>"

# Track open items before closing (actionable/needs-owner block `complete`; deferred/dropped require --reason)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" open-item \
  --id "<slug>" \
  --status "<actionable|needs-owner|deferred|dropped|done>" \
  --title "<short title>" \
  --reason "<concrete trigger for deferred, rationale for dropped, or question summary for needs-owner>"

# Pause for an explicit human decision, then resume once answered (auto-resumes on Question Cards · qc-* replies)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" pause --reason "<reason>"
node "$SKILL_DIR/scripts/agy-goal-state.mjs" resume

# Cancel if the user asks to stop or the request was read-only
node "$SKILL_DIR/scripts/agy-goal-state.mjs" cancel

# Mark complete once all closure gates pass
node "$SKILL_DIR/scripts/agy-goal-state.mjs" complete --summary "<summary>"
```

Completion gates on `complete`:
- If `worktree` is recorded and exists, tracked files must be clean, and `HEAD` must be an ancestor of `targetRef` (defaults to `origin/main`) unless `--allow-non-ancestor` or `--allow-unpushed` is passed.
- If `worktree` was recorded and already removed before `complete`, `startingCheckout` must exist and be clean, and both `worktreeHeadSha` (auto-captured by `checkpoint` while the worktree exists, or passed via `--head-sha <sha>`) and `startingCheckout` `HEAD` must be ancestors of `targetRef`. If `worktreeHeadSha` is missing, `complete` fails closed unless `--allow-non-ancestor` (verified squash-merge PR) or `--allow-unpushed` (authorized local-only run) is passed.
- If `worktree` is unset and `startingCheckout` is recorded, `startingCheckout` must exist and be a clean Git repository (non-Git or missing paths fail closed even with `--allow-unpushed`), and its `HEAD` must be an ancestor of `targetRef` unless `--allow-non-ancestor` or `--allow-unpushed` is passed.
- If neither `worktree` nor `startingCheckout` is recorded and `complete` runs inside a Git repository, `.git/`, or bare repo, `complete` checks any `scripts/checkpoint.py` pending submission and tracked cleanliness (in a worktree) and fails closed unless `--allow-unpushed` is passed (`--allow-non-ancestor` does not waive recording a checkout). Outside any Git repository, `complete` succeeds for non-Git goals.
- If a `scripts/checkpoint.py` record exists for `(conversationId, createdAtEpoch)`, it must have no unresolved `pending` submission.
- If `openItems` are recorded via `open-item`, zero `actionable` and zero `needs-owner` items may remain, and every `deferred` item must carry a non-empty trigger/reason (listed in `warnings` on completion).

Runtime state is stored outside tracked source at `~/.gemini/config/state/finish-feature/<conversationId>.json` (`0700` dir, `0600` files; overrideable via `FINISH_FEATURE_STATE_DIR` for tests).

## Mapping to `scripts/checkpoint.py` and private Run Ledger

Use the `conversationId` and `createdAtEpoch` from `agy-goal-state.mjs status` as `--thread` and `--created` for `scripts/checkpoint.py`:

```sh
THREAD_ID="<conversationId>"
GOAL_CREATED_AT="<createdAtEpoch>"
COMMON_DIR="$(git -C "$OWNED_CHECKOUT" rev-parse --path-format=absolute --git-common-dir)"
# Keep the private Run Ledger beside the checkpoint record under "$COMMON_DIR/finish-feature/" (0700 dir, 0600 file), outside tracked source.

python3 "$SKILL_DIR/scripts/checkpoint.py" \
  --repo "$OWNED_CHECKOUT" \
  --thread "$THREAD_ID" \
  --created "$GOAL_CREATED_AT" \
  show
```

Each `--reset` increments `createdAtEpoch` strictly above the prior record so a successor Goal never collides with an earlier `checkpoint.py` record.

## Independent contrarian review

Use the project's authorized independent read-only reviewer (`invoke_subagent` with `TypeName: "research"`). Preserve host permission checks and record the actual route, reviewed revision, evidence and verdict. If unavailable, report the gap and hold the affected work. Use the **2-message flow** in [contrarian-review.md](contrarian-review.md): send Msg 1 neutral (outcome, boundaries, candidate repo/worktree, raw source paths — **no** plan, diff, or author evidence) to derive independent failure cases; once Msg 1 replies, send deferred Msg 2 via `send_message` with the proposed plan/changes, candidate diff, evidence, and reconciliation questions, and **wait for Msg 2's verdict before editing**.

## Worktrees, UI E2E, and async waits in Antigravity

- **Worktrees:** Antigravity does not automatically attach new Git worktrees to the chat UI; always pass `-C <worktree>` and explicit absolute paths in commands and file edits, and never modify the original checkout on `main`.
- **Browser UI E2E:** Delegate interactive web/UI validation to the `browser` subagent (never curl or bypass the browser UI).
- **Async waits:** Use `schedule` (one-shot timer) or `run_command` with `NotificationTimeoutSeconds` and wait reactively; never use shell `sleep` as a polling timer.

## Hook configuration reference

`~/.gemini/config/hooks.json` must register `finish-feature-loop`:
- `PreInvocation`: `node "$SKILL_DIR/scripts/agy-pre-invocation-hook.mjs"`
- `Stop`: `node "$SKILL_DIR/scripts/agy-stop-hook.mjs"`
