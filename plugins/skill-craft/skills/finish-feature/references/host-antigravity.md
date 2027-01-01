# Antigravity Host Guide (`finish-feature`)

Use this guide when running `finish-feature` inside **Google Antigravity** (`agy`). Keep the main [SKILL.md](../SKILL.md) procedures and [recovery](recovery.md), [iteration](iteration.md), and [contrarian-review](contrarian-review.md) rules intact.

## Package binding

Set `SKILL_DIR` to the absolute directory of the loaded skill. Verify Node and the required hooks before execution. Installing this skill does not register or trust hooks. If missing, report the gap and stop before shared effects.

## Invocation and Goal loop lifecycle

Antigravity does not expose `get_goal` or `update_goal` tools; `/goal` is a user-only chat command, and `~/.gemini/config/hooks.json` (`finish-feature-loop`) pairs `PreInvocation` and `Stop` hooks with `scripts/agy-goal-state.mjs` so continuation works reliably:

- **Direct invocation:** `/finish-feature <outcome>`, `/skill-craft:finish-feature <outcome>`, `/shape-and-ship <outcome>`, or `/skill-craft:shape-and-ship <outcome>` (or bare `/finish-feature` mid-conversation to finish active work).
- **Combined with `/goal`:** `/goal Use /skill-craft:finish-feature to deliver <outcome> for <users>. ...` or `/goal Use /skill-craft:shape-and-ship to deliver <outcome> for <users>. ...`
- **Question Cards auto-resume (wake-up deduplication):** To honor `question-cards`’s final-tool-call rule, generate a fresh `roundId` (`qc-<12hex>`, matching `^[a-z0-9][a-z0-9_-]{0,63}$`), run `pause --kind question-cards --round <roundId> [--open-items <id1,id2>] --reason "..."` **before** calling `present_question_cards` with that `roundId`. For a review-return card, mint a fresh `roundId` and pass `--parent-round <origRoundId>` (carrying forward the active pause family and open-item bindings across `orig -> rev1 -> rev2` chains; unrelated re-pauses without `--parent-round` stay disjoint). On a confirmed presentation error for a fresh round, run `resume` immediately; on a confirmed review-return error while the original card is still live, do **not** `resume` — retry with a fresh `roundId` + `--parent-round <origRoundId>`, or roll back with `pause --kind question-cards --round <origRoundId>`. On a timeout or unknown outcome, reconcile whether the card rendered before resuming or retrying. Side-pane reopens use manual `resume`. When the user submits a matching production card header (`Question Cards · <roundId>`, `Grill with Docs · <roundId>`, or `GrillMe · <roundId>`, never `Demo · …`, with a non-empty body after line 1) for any round in the active pause family, `PreInvocation` atomically consumes the entire family (retaining the last 64 consumed IDs across `start --reset` and re-arms), resumes the loop, warns if a pre-review sibling was submitted while a review-return card was pending, surfaces covered vs remaining open items, and instructs verification against `question-cards/SKILL.md` before acting. In-chat review requests carrying a trailing `Snapshot {...}` for the active pause family keep `status: paused` and inject a review-only directive. Wake-up deduplication is not proof of submission authenticity. Plain-chat replies while paused keep `status: paused` and inject a reminder to check the reply and run `resume` or `cancel`.
- **Cancellation, compaction & stalls:** Only standalone explicit cancel commands (`stop`/`cancel`/`abort` with optional loop name, or `/cancel`) cancel an active or paused loop; negated prose and card-reply bodies never cancel. `/compact` recovery works for both `active` and `paused` goals and reloads `shape-and-ship/SKILL.md` alongside `finish-feature/SKILL.md` when `triggerSkill === 'shape-and-ship'`. Repeated rapid stops without semantic progress set `status: stalled` with a persisted `pendingStallNotice` surfaced via `status` and delivered once on the next `PreInvocation`.
- **Read-only planning or advice alone:** If the `PreInvocation` hook auto-armed a loop on a read-only planning/advice prompt, immediately cancel it before replying:
  ```sh
  node "$SKILL_DIR/scripts/agy-goal-state.mjs" cancel
  ```

### CLI commands (`agy-goal-state.mjs`)

`ANTIGRAVITY_CONVERSATION_ID` is normally present in the environment; pass `--conversation <id>` if needed.

```sh
# Inspect current Goal state (returns conversationId and createdAtEpoch)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" status

# Arm or sync the exact synthesized objective (fails closed if paused; pass --reset only after handoff)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" start --skill "<finish-feature|shape-and-ship>" --objective "<objective>"

# Start a fresh successor Goal only after following references/recovery.md handoff rules (preserves triggerSkill & sets closurePolicy: reconciled)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" start --reset --objective "<objective>"

# Record milestone checkpoints (advances lastCheckpointAt / resets fast-stall counter only on semantic change)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" checkpoint \
  --worktree "<path>" \
  --starting-checkout "<repo-path>" \
  --target-ref "origin/main" \
  --plan "<plan-path>" \
  --note "<run-ledger-path>" \
  --handoff "<what is done and next>"

# Track open items before closing (status transitions to deferred/dropped/needs-owner require a fresh --reason)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" open-item \
  --id "<slug>" \
  --status "<actionable|needs-owner|deferred|dropped|done>" \
  --title "<short title>" \
  --reason "<concrete trigger for deferred, rationale for dropped, or question summary for needs-owner>"

# Pause BEFORE calling present_question_cards(roundId: <roundId>) as the final tool call (rejects consumed roundIds, terminal states, and unknown flags)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" pause --kind question-cards --round "<roundId>" [--parent-round "<origRoundId>"] [--open-items "<id1,id2>"] --reason "<reason>"
node "$SKILL_DIR/scripts/agy-goal-state.mjs" resume

# Cancel if the user asks to stop or the request was read-only (clears pending pause fields)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" cancel

# Mark complete only from active status once all closure gates pass (--reconciled-empty required when closurePolicy is reconciled and openItems is empty)
node "$SKILL_DIR/scripts/agy-goal-state.mjs" complete --summary "<summary>" [--reconciled-empty "<basis>"]
```

Completion gates on `complete`:
- Resolve holds or stalls before an authorized `resume`. Resuming after `max_continuations` preserves the count, so expect another stop at the cap. Never resume a cancelled or completed Goal.
- If `worktree` is recorded and exists, tracked files must be clean, and `HEAD` must be an ancestor of `targetRef` (defaults to `origin/main`) unless `--allow-non-ancestor` or `--allow-unpushed` is passed.
- If `worktree` was recorded and already removed before `complete`, `startingCheckout` must exist and be clean, and both `worktreeHeadSha` (auto-captured by `checkpoint` while the worktree exists, or passed via `--head-sha <sha>`) and `startingCheckout` `HEAD` must be ancestors of `targetRef`. If `worktreeHeadSha` is missing, `complete` fails closed unless `--allow-non-ancestor` (verified squash-merge PR) or `--allow-unpushed` (authorized local-only run) is passed.
- If `worktree` is unset and `startingCheckout` is recorded, `startingCheckout` must exist and be a clean Git repository (non-Git or missing paths fail closed even with `--allow-unpushed`), and its `HEAD` must be an ancestor of `targetRef` unless `--allow-non-ancestor` or `--allow-unpushed` is passed.
- If neither `worktree` nor `startingCheckout` is recorded and `complete` runs inside a Git repository, `.git/`, or bare repo, `complete` checks any `scripts/checkpoint.py` pending submission and tracked cleanliness (in a worktree) and fails closed unless `--allow-unpushed` is passed (`--allow-non-ancestor` does not waive recording a checkout). Outside any Git repository, `complete` succeeds for non-Git goals.
- If a `scripts/checkpoint.py` record exists for `(conversationId, createdAtEpoch)`, it must have no unresolved `pending` submission.
- If `openItems` are recorded via `open-item`, zero `actionable` and zero `needs-owner` items may remain, and every `deferred` and `dropped` item must carry a non-empty reason (`deferred` triggers are listed in `warnings` on completion).
- New goals carry `closurePolicy: "reconciled"` (preserved across `start --reset`): completing with an empty `openItems` list requires `--reconciled-empty "<basis>"` to prevent accidental empty closure (legacy goals without `closurePolicy` remain backwards-compatible).

Runtime state is stored outside tracked source at `~/.gemini/config/state/finish-feature/<conversationId>.json` (`0700` dir, `0600` files; overrideable via `FINISH_FEATURE_STATE_DIR` for tests). Mutations serialize through an owner-verified sibling lock (`<conversationId>.lock`, `O_CREAT | O_EXCL`) with bounded retry and **no blind timeout stealing**; contention fails visibly with `STATE_LOCK_CONTENTION` rather than clobbering or stealing a live lock.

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
