# Publication and recovery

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
checkpoint init
checkpoint show
checkpoint reserve 0 publish-1 origin-main "$TESTED_SHA"
# Check exit status before formatting/submitting! Submit only the immutable reserved SHA.
checkpoint settle 1 publish-1 origin-main confirmed "$RECEIPT_ID"
```

- Fresh operation ID per distinct submission; stable nonsecret target label. Keep prior receipts.
- A pending reservation on resume grants **no** submission rights; reload and reconcile. Never clear claims by deleting files, changing keys, or waiting out timeouts.
- Settle `confirmed` (verified target + receipt), `not-submitted` (proven nonexecution), or `failed --reconciled` (after accounting for partial effects, retained locks, and active jobs). **Only settle after confirming the original executor cannot still submit and provider evidence covers this exact operation/target (`--reconciled` records your attestation and cannot inspect provider state).** Keep monitoring jobs referenced by confirmed receipts; if a job later fails, reconcile all partial effects before any retry.
- `checkpoint.py` serializes within one clone/common-dir; across clones/hosts use one shared provider coordinator or hold conflicting actions.

## Delivery verification

- One executor owns each external action; record intent before push/PR/deploy/spend, then observed receipt (IDs, SHA, tree, env, sanitized links). Redact secrets.
- On resume, check live Git/provider/job state and reattach by original job ID before rebasing. Never replay ambiguous effects.
- Moved `main`: refresh, preserve both sides, revalidate changed candidate. Never force-push or bypass protections. Check merge SHA and tree against candidate (reachability + provider record + tree for squash merges).
- CI: match repo, workflow, event, landed SHA, run, attempt, and required jobs; wait for terminal results. Missing, skipped, cancelled, wrong-revision, or red CI = unverified. If **no hosted CI exists**, run the repo's own test gate on the landed commit, report what it does not cover, and escalate for an owner decision if no repo gate exists either.
- Docs commit B following results for A: verify B while linking A's unchanged outcome history.
