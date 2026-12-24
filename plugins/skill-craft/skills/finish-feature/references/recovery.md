# Publication and recovery

## One record for each native Goal

For a trusted POSIX checkout with Python 3.9+ and Git 2.31+, use the installed [checkpoint helper](../scripts/checkpoint.py) unless the repository already has a single equivalent durable coordinator. Choose once before any shared action. Use the same original clone across resumes. Identify the record by the live Goal's thread ID and creation timestamp, never by a branch or a summary. Keep the repository identity, approved destination, latest plan, independent review, scenario results and next step in a private companion note beside the record. Keep evidence identifiers short, stable and nonsecret. Do not write credentials, signed URLs, raw user content or tokens into arguments or records.

### Shared restrictions

At handoff or resume, check unresolved effects under the existing ownership and exclusion rules below. Keep identities, job details and evidence in the private record. On an authorized shared surface, distinguish each affected action. State what must wait, who can confirm clearance and what may continue. Keep the original scope and duration of any no-repeat instruction. State it as an action rule alongside the safe status. A restriction proves neither acceptance nor completion. For example:

> Reconciliation is still pending. Continue the independent audit. Wait for operator clearance before editing the affected checkout. Do not resubmit, even after edits resume.

An acknowledgement or a missing pending flag cannot establish completion. Check the original outcome, any continuing job and partial effects. After verified reconciliation, update the same surface promptly to lift only that restriction. Preserve independent holds and never infer permission to replay. If no safe channel is authorized, keep the conflicting action on hold and seek authorized coordination without disclosing details.

### Successor Goals and shared operations

Before initializing a new Goal for related work, locate earlier records by thread, repo and affected target, including prior Goal creation times and any active peer claims. Check pending submissions and confirmed submissions whose jobs might still be running or partially failed. A new timestamp is a distinct run. Never rename, reset or inherit submission rights from another record.

For overlapping work, acquire or coordinate shared exclusion across the old and new executors using the repository or provider mechanism. Hold it through reconciliation, handoff and acceptance of the new claim. Check again for late receipts or changed ownership under that exclusion. Verify the former executor cannot still submit. Follow the original job and account for partial effects even after a confirmed receipt. Record the predecessor locator, authoritative outcome, remaining obligations and transfer of ownership in the new note. If exclusive handoff is unavailable, keep conflicting work on hold and continue independent work. A per-Goal file lock alone cannot coordinate two Goals. Existing runs continue with their original record and coordinator.

Example for an authorized direct publication. Substitute the actual values from the Goal, checks and provider. Run these separately as each condition is met.

```sh
checkpoint() {
  python3 "$SKILL_DIR/scripts/checkpoint.py" --repo "$OWNED_CHECKOUT" \
    --thread "$THREAD_ID" --created "$GOAL_CREATED_AT" "$@"
}
checkpoint init
checkpoint show
checkpoint reserve 0 publish-1 origin-main "$TESTED_SHA"
# Only the successful reserving executor may now submit once using the reserved SHA.
# After checking the actual landing against that reservation
checkpoint settle 1 publish-1 origin-main confirmed "$RECEIPT_ID"
```

- Use the installed skill directory for SKILL_DIR. Initialize only on a genuinely new run. On resume start with show. Keep the returned generation for the next write. Use one fresh operation ID per distinct submission and a stable target label tied to the verified remote or environment in the note. Never put a credential in a label. Preserve prior receipts.
- A successful reserve establishes a durable pending claim. Check the checkpoint command’s own exit status before formatting its output or submitting, since a successful formatter can hide a failed reservation. Recheck goal, authorization, ownership, destination, reviewed base, clean candidate, automation and evidence immediately before submission. Submit the immutable reserved SHA or exact tested artifact. If a route requires HEAD, keep exclusive checkout ownership and recheck its identity at submission. A listed pending operation grants **no** submission rights on resume. A stale or unsuccessful writer must reload and reconcile. Never clear a claim by deleting files, changing keys or waiting out a timeout.
- For related submissions, reuse the proven reservation, dispatch and recovery path. Supply each operation's exact target, artifact, flags and expected evidence independently. Retest the common coordinator when it changes. Otherwise focus the next check on the differences that could redirect, duplicate or incorrectly qualify that operation. Use separate reservations and keep prior receipts.
- Only settle after confirming the original executor has finished or can no longer submit and the provider has authoritative evidence for this exact target and operation. Use confirmed for a verified submission, failed for a terminal failure or not-submitted for proven nonexecution. For failed submissions, identify and account for partial effects, retained locks and still-running jobs first. Keep the reservation pending if any consequence is uncertain. Only then pass --reconciled with failed. This flag records your attestation and cannot inspect provider state. A missing receipt, timeout or dead process alone proves none of these. Use provider idempotency when available. Keep monitoring any job referenced by a confirmed receipt. If that job later fails, reconcile all partial effects before any retry, even if the submission reservation was already settled. Preserve the failed job and link a reviewed repair to it. Keep conflicting effects on hold while any consequence remains uncertain. A receipt alone cannot establish CI or product success.
- This guard serializes submissions within one run and Git common directory. Continue unrelated planning, coding and testing while an effect is unresolved. For multiple clones, hosts, nonlocal storage, unsupported platforms or an existing run without this record, reconcile first and use one shared provider or repository coordinator with equivalent exclusion. Never silently initialize an alternate store. If coordination cannot be guaranteed, hold the affected effect. Checkpoint records are local operational evidence, not a security boundary against another user with write access.

## Evidence and delivery

- One executor owns the run across each external action. Use an exclusive lock, atomic updates and protected storage. Preserve interrupted work. Verify any prior owner is gone before taking over.
- Keep the objective reference, worktree, target, base, plan and review identities, case results and outstanding obligations. Record intent before a push, PR, deploy or chargeable action, then its observed receipt. Persist IDs, candidate SHA and tree, environment, nonsecret flags and evidence links. Redact secrets from logs and store protected references to credentials separately. Capture wrapper output privately and return only the needed status fields, job IDs and safe diagnostics. Startup banners and recovery commands can repeat secret arguments.
- On resume check actual Git, provider and environment state. Reattach to an active job by ID and original candidate before rebasing. Preserve holds and check each deployment phase. Never replay an ambiguous effect. Reconcile existing operations or hold only the affected action.
- If main moves before publication, refresh against the current required base, preserve both sides and revalidate the changed candidate. Never force-push or bypass protections. Use a permitted fast-forward, PR or queue. Validate the prospective integration before landing. If the route cannot do that, resolve a safe alternative. Check actual merge identity and tree against the candidate. Investigate and revalidate mismatches.
- A direct push can be reachable behind a newer tip. A squash may preserve content without ancestry. Use provider records, reachability and tree identity together. A pending PR is unfinished.
- Match repository, required workflow, main event, landed SHA, run, attempt and required jobs. Wait for actual terminal results. Missing, skipped, cancelled, wrong-revision or red CI leaves the checkpoint unverified. Preserve failures and link a verified replacement. If no CI exists, name the repository’s own test gate as the stand-in, report its result on the landed commit and say what it does not run. Surface the gap for an owner decision only when there is no such gate.
- Publish reusable lessons in docs. If results for A produce a docs commit B, verify B. Keep B’s unchanged outcomes in the linked durable result history so no extra commit is needed. A new failure or changed conclusion reopens the work.
