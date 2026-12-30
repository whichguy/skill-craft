# Publication and recovery

## Codex Goal checks

Compare the live thread, creation time and objective with the original ledger, latest request and holds. Use the current tool contract. Only the coordinator changes status.

| Observed state | Next action |
|---|---|
| No Goal or completed predecessor | For an explicit new Goal request only, reconcile predecessor effects below, then create once. Verify the returned objective, active state and identity. Do not reopen completed work on a replay. |
| Matching active Goal | Rejoin the existing ledger and pending jobs. Continue the next authorized step once. A status question does not change scope. |
| Blocked, paused or limited | Preserve the Goal and holds. Only the user or host can reactivate it. On a follow-up, continue separately authorized independent work where permitted. If continuation matters, explain the remaining constraint and next action once per change. Claim automatic continuation only after observing the same Goal active again. |
| Different unfinished Goal, unclear identity, missing tools or failed read | Never treat this as an empty slot. Keep conflicting work on hold. Report the conflict or missing capability. A local ledger cannot establish host state. |

On a collision, interrupted write or unclear receipt, reread once and reconcile the original operation. Never blindly retry. If unresolved, preserve the original ledger and hold further writes. Record the trigger, observed transition, remaining blocker and next safe action. Separate approvals and scope changes from explicit restart requests. A later active state alone does not identify who resumed it.

Before a status change, reread and require the same active Goal and unchanged authority. Stop on a mismatch. The read and write are not atomic. Verify the returned identity and status. Honor budget limits and report final usage on budgeted completion.

- Pause only on an explicit user request. Report the returned status and stop.
- Block only after the same impasse persists for three consecutive Goal turns including the initial turn, with no meaningful authorized progress possible without input or an external change. Then mark blocked. Count turns, not calls. Reset on resume or a changed blocker.
- Complete only after all delivery gates pass. If already completed, verify the original outcome without issuing another update.

## One record for each native Goal

Trusted POSIX checkout + Python 3.9+ + Git 2.31+: use `scripts/checkpoint.py` unless the repo already has a single **equivalent durable coordinator** (single-flight pre-submit reservation + durable pending state across crashes + post-outcome reconciliation). Key by live Goal `(thread, created)`, never by branch or summary. Keep Run Ledger beside it (`0700` dir, `0600` file). Never store secrets, signed URLs, or tokens.

### Shared restrictions (parallel handoffs)

On resume/handoff, check unresolved effects before acting. On authorized shared surfaces, state separately what must wait, who confirms clearance, and what may continue. **Keep no-repeat prohibitions explicit as an action rule separate from status**, e.g.:

> Reconciliation is still pending. Continue the independent audit. Wait for operator clearance before editing the affected checkout. Do not resubmit, even after edits resume.

A cleared pending flag or acknowledgement alone never proves completion — verify the original outcome, active jobs, and partial effects before lifting only that restriction.

### Successor Goals and `checkpoint.py`

Before starting a successor Goal on related work, locate prior records by thread, repo, and target. Check pending and confirmed-but-still-running operations. Never rename, reset, or inherit submission rights across timestamps. Hold shared exclusion across old/new executors while reconciling, and verify the old executor can no longer submit.

```sh
checkpoint() { python3 "$SKILL_DIR/scripts/checkpoint.py" --repo "$OWNED_CHECKOUT" --thread "$THREAD_ID" --created "$GOAL_CREATED_AT" "$@"; }
# Fresh Goal only. On resume start with show, never init.
checkpoint init || exit 1
checkpoint show || exit 1
reservation=$(mktemp "$COMMON_DIR/finish-feature/reserve.XXXXXXXX") || exit 1
checkpoint reserve 0 publish-1 origin-main "$TESTED_SHA" >"$reservation" || exit 1
# Verify and record this private file in the ledger. Only the original winner may
# dispatch once, using the immutable reserved SHA. Stop here until the
# external receipt has been reconciled.
```

After verification, in the same shell, use the matching receipt ID.

```sh
checkpoint settle 1 publish-1 origin-main confirmed "$RECEIPT_ID" --expect-reservation "$reservation"
```

- Fresh operation ID per distinct submission; stable nonsecret target label. Keep prior receipts.
- A pending reservation on resume grants **no** submission rights; reload and reconcile. Never clear claims by deleting files, changing keys, or waiting out timeouts.
- Settle `confirmed` (verified target + receipt), `not-submitted` (proven nonexecution), or `failed --reconciled` (after accounting for partial effects, retained locks, and active jobs). **Only settle after confirming the original executor cannot still submit and provider evidence covers this exact operation/target (`--reconciled` records your attestation and cannot inspect provider state).** Keep monitoring jobs referenced by confirmed receipts; if a job later fails, reconcile all partial effects before any retry.
- `checkpoint.py` serializes within one clone/common-dir; across clones/hosts use one shared provider coordinator or hold conflicting actions.

## Plugin replacement

Record the loaded plugin and skill versions, checkpoint format (v1), canonical Git common directory and Goal identity at start. Keep the original reserve output separately in the private run directory. Before dispatch, verify the complete output against the intended reservation and record the path and operation in the ledger. A failed command, pipeline, incomplete capture or interrupted reservation stops dispatch.

**Do not resubmit.** A missing executable says nothing about a remote effect. This applies before dispatch, after install or merge, and on resume.

1. Resolve the active finish-feature root again from the host's trusted plugin registration rather than a turn-start path. In Codex, refresh the skill listing. If stale, inspect the skills section of a fresh local `codex debug prompt-input` in the same trusted workspace and profile. Keep the full prompt private. Match the enabled publisher, plugin, skill and root mapping. If ambiguous or unavailable, stop. Reset `SKILL_DIR` and any cached commands. Check the needed helper and its interface, including `settle --help` for the guard. Repeat for evidence-diff and other helpers. Never choose a directory by version sort, use a project fallback, restore retired code or change hook trust. On another swap, start this check again.
2. Run `checkpoint show` against the original Goal and common directory. A surviving checkout of that clone is sufficient. Match format, thread, creation epoch, generation, operation, target, reserved SHA and tree with the original evidence. Inspect history first. If already settled, verify that outcome and continue monitoring the original job. Leave newer reservations untouched. If incompatible, missing or conflicting, preserve the record and report the missing helper or evidence and next reconciliation step.
3. Exclude the old executor. Check the original provider job, exact installed IDs or remote revision, and any partial effects. Unknown or ambiguous outcomes stay pending. A rejected merge alone does not prove nonexecution. After proven nonexecution use `not-submitted`. Account for all partial effects before `failed --reconciled`. A successful install needs only the missing settlement.
4. Retry only the guarded settlement with the saved file. The guard is opt-in for v1 compatibility. With the flag, the helper compares the full reservation and history under lock and verifies the reserved commit and tree independently of current HEAD. It cannot verify the provider receipt. After a lost reply or stale writer, return to step 2. Never rebuild the file from `show`, pass the live checkpoint or drop a required guard on rollback.

For a legacy operation created before capture was supported, use the original settlement interface only after the independent ledger and authoritative receipt establish the same identity, reservation and outcome, with no competing executor. Otherwise hold for reconciliation. A lost capture from a guarded operation is not a legacy operation.

## Delivery verification

- One executor owns each external action; record intent before push/PR/deploy/spend, then observed receipt (IDs, SHA, tree, env, sanitized links). Redact secrets.
- On resume, check live Git/provider/job state and reattach by original job ID before rebasing. Never replay ambiguous effects.
- Moved `main`: refresh, preserve both sides, revalidate changed candidate. Never force-push or bypass protections. Check merge SHA and tree against candidate (reachability + provider record + tree for squash merges).
- CI: match repo, workflow, event, landed SHA, run, attempt, and required jobs; wait for terminal results. Missing, skipped, cancelled, wrong-revision, or red CI = unverified. If **no hosted CI exists**, run the repo's own test gate on the landed commit, report what it does not cover, and escalate for an owner decision if no repo gate exists either.
- Docs commit B following results for A: verify B while linking A's unchanged outcome history.
