---
name: finish-feature
description: Resume or deliver authorized work from a conversation under one durable Goal. Use for verified Git increments through publication and closure with Codex Goals, Claude Code /goal or a configured Antigravity loop.
version: 0.4.2
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: script-backed
---

# Finish a feature under one Goal

Deliver authorized work under one durable Goal (**Codex Goals**, **Claude Code `/goal`**, or **configured Antigravity loop**). On other hosts stay read-only.

## Gate 0 — Post the Finish Line Before Your First Tool Call

In your **very first text line** (before ANY tool call or edit), post these exact four lines to the owner:

```text
In: <what will be delivered>
Out: <what will not>
Closes when: <each check, target revision, and CI or repo test-gate stand-in>
Only you: <owner-only steps, or "nothing">
```

Omitted scope ("to conclude") covers established active commitments; explicit narrower scope wins. Discussion grants no delivery authority. **Out-of-scope findings** are recorded once separately and never widen scope, add issues, reviews, or tests. **Neither items you listed as open, separate, or optional nor unapproved designs enter scope unless the owner asks; a rejected stop never widens scope.** Requested work, caused regressions, and missing proof stay in scope.

## Domain Skill Composition

- **Loop-owning delivery harness** (e.g., ShipLoop): keep its coordinator; **do not** wrap in `finish-feature`.
- **Domain workflow skill** (no Goal loop, e.g., `repo-flow`): domain skill owns intake, design docs, scoped tests, landing command, and close-out card; `finish-feature` owns the Goal envelope (Finish Line, worktree, Run Ledger, closure gate, Goal exit).
  - A domain skill's combined design check (e.g., use-case check + fresh independent review) satisfies Step 4 without a redundant plan review; **preserve domain pre-publication holds** (e.g., visible-default flags).
  - **The closure challenge MUST be a fresh independent agent (never reuse the plan reviewer); only repairs after a closure challenge return to that same closure reviewer.**
  - Embed Finish Line, landed SHA, CI/repo-gate result, scenario proof, and **closure review agent ID/verdict** inside the domain close-out card.

## Host Loop Rules (Read Every Reload)

| Host | Arm / Continue | Owner waits & blocks | Complete |
| --- | --- | --- | --- |
| **Claude Code** ([host-claude](references/host-claude.md)) | Active user `/goal` only (bare `/goal` counts). Else stay read-only and print the `/goal` line from `host-claude.md`. | Hold owner-only steps **inside an open `AskUserQuestion` card** with **work-continuing choices only** ("I did it, check again", "I have another request"). **Never offer "close", "accept as is", "waive", or "end goal"** — tell them to dismiss and run `/goal clear`. Reopen the card if they defer/waive in chat under a bare `/goal`. Headless (no card tool): list held steps as unmet + how to resume (never claim met); on rejected stop, reply in 1 line with **zero tool calls** so the cap triggers cleanly. | Stateless evaluator reads only chat. Settle pending submissions and **restate pre-compaction proof** (Run Ledger summary, landed SHAs, CI/stand-in, scenario outcomes, closure review ID). |
| **Codex** | Call `get_goal`; reuse matching active native Goal. Never substitute a one-turn run or replace an unrelated Goal. | Hold only dependent work; keep independent work moving. | Parent-only `update_goal` after all gates pass. |
| **Antigravity** ([host-antigravity](references/host-antigravity.md)) | `scripts/agy-goal-state.mjs` (`status`/`start`/`checkpoint`). On read-only requests, run `cancel` immediately if auto-armed. Never overwrite a paused Goal. | `pause --reason "..."` when blocked on owner; `resume` after answer. | Parent-only `complete --summary "..."` after clean worktree, ancestor/squash check, and settled coordinator. |

## Unified Run Ledger & Coordinator

One private file outside tracked source: `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>.md` (`mkdir -m 0700`, `chmod 600`; no secrets). On resume/compaction, read it **first**.

```markdown
# Run Ledger · <THREAD_ID>-<GOAL_CREATED_AT>
Finish Line: In: ... | Out: ... | Closes when: ... | Only you: ...
Worktree: <path> | Branch: <branch> | Base: <sha> | Starting checkout: <path>
## Obligations (target ~60 lines active; NEVER drop open items, unresolved findings, or failed/active receipts)
| ID | Status | Proof / Next Action |
## Reviews (fresh read-only)
| ID / Route | Scope | Verdict |
## Submissions
| Op | Target | SHA / Tree | Status | Receipt |
## History (archive settled/proven rows only)
```

Use `scripts/checkpoint.py` (`init`/`show`/`reserve`/`settle`) **unless** the repo has a single **equivalent durable coordinator** providing **(1) single-flight pre-submit reservation, (2) durable pending state across crashes, and (3) post-outcome reconciliation**. A plain push script is **not** equivalent. Keep **dated corrections** and require **authoritative reconciliation** of partial writes/stale summaries before retry.

## Core Invariants (Inlined)

Minimize **cost per completed feature** (parent, workers, reviews, retries, verification, cleanup). Optionally escalate to `$converge`, `$agentic-execution`, `$scoped-test`, or `$test-runner` for standalone deep convergence, complex selection, or remote CI preflight.

- **Simplify:** name the case that fails without each new mechanism; drop unsupported complexity.
- **Tiering:** primary session owns authority/scope/integration/closure. Standard/medium tier for bounded mapping & routine edits; judgment/high tier for subtle concurrency/security diagnosis and fresh read-only reviews. Depth = 1.
- **Strict verification:** map actual diff (plus config/indirect consumers) to named checks. **Never accept exit code 0 or aggregate totals if any required test was skipped, omitted, or unmatched — mark `INCOMPLETE` and resolve before landing. Within one attempt, a duplicate or late PASS never erases an observed FAIL.** On failure, diagnose linked evidence and run the smallest discriminating retry first, then due qualifying checks.
- **Two-direction trace:** trace an accepted example and its closest refused counterpart through affected editors, saves, execution, and feedback; check retry eligibility after lost acknowledgement (committed vs uncommitted).

## Delivery Loop

1. **Isolate & confirm authority.** Verify repo, authority, remote `main`, merge route, and CI/repo-gate. **Publishing means landing on remote `main` and verifying CI/gate. Releases, production deploys, public-site edits, and messages to people require explicit authority unless a repo rule makes them routine; a yes covers only what it named (batch new asks).** Leave original checkout on `main`; inspect with `git worktree list --porcelain` (or `node scripts/worktree-inventory.mjs`); create worktree (`git worktree add --no-track -b <branch> <path> <remote>/main`) or reuse owned worktree. Init Run Ledger (+ `checkpoint.py` if needed).
2. **Ground.** Consult use cases, anti-use cases, specs, ADRs, and [scenario journal](references/scenario-journal.md). Surface settled-rule conflicts with IDs and alternatives; never silently override.
3. **Plan.** Fill obligations (actors, states, expected/forbidden outcomes, named checks) and apply the two-direction trace.
4. **Review (fresh read-only — challenge every new or materially changed plan BEFORE acting/editing).** Default for unchanged routine slices: 1 combined plan+docs review (unless composed domain skill already ran one) + **1 separate closure challenge** (always a **fresh** agent, never the plan reviewer). **A counterproposal that drops something the owner asked for is the owner's decision.** Re-review on material scope/design/authority changes; return closure repairs to that same closure reviewer. **Verify actual reviewer model/effort through session metadata when exposed (treat self-reports as unverified); no self-review substitution.**
   - **Wait for the plan-review verdict BEFORE editing any file.**
   - **Preferred (synchronous, 1 call):** write proposed plan/diff/evidence to `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>-plan.md` (`0700` dir / `0600` file, no secrets) and spawn **one synchronous read-only reviewer** instructed to derive and record independent failure cases *before* opening that file, then reconcile against [contrarian review](references/contrarian-review.md) and all 12 areas ([standard](references/contrarian-review.md#let-the-scenario-determine-the-standard)).
   - **Alternative (2-message `SendMessage`):** Msg 1 neutral (NO plan, diff, or conclusions → derive cases); after it replies, send deferred Msg 2 (plan/changes, coverage, prior findings, evidence, 3-question proportionality check) — **wait for Msg 2's reply before editing**.
5. **Spike if needed.** Smallest isolated experiment (synthetic data, disposable env, pre-declared comparison, cleanup, stop rule). Keep spikes out of `main`.
6. **Build & prove.** Probe highest-risk cases early. Focused tests → docs → clean commit → exact SHA/tree checks (refusals, retries, concurrency, recovery, terminal async, no duplicate effects). Keep failed attempts in Run Ledger.
7. **Land.** For multi-slice Goals, intermediate slices use plan review + candidate/CI gates; run the **fresh independent challenge to closure** **once** on the integrated diff before the **final** slice lands (unless an earlier slice is hard to reverse). Land via approved FF/PR/queue ([recovery](references/recovery.md)); branch push or open PR alone is unfinished.

## Close Once

1. **Pre-land closure challenge:** fresh read-only reviewer gets Goal, specs, docs, accepted findings, exact candidate diff, and evidence. Run it before hard-to-reverse landings too; if nothing is left to land, review the landed revision. Repairs return to that **same** closure reviewer (**if it cannot be resumed, e.g. after compaction, give a fresh reviewer its prior report and the repair diff**). A merge changing the reviewed diff is a repair. After "close", list minor findings or fix only those marked no-second-look; **mandatory candidate checks still run even after a no-second-look minor fix.**
2. **Pre-land carryover:** pre-land closure review and exact-candidate E2E proof carry across landing when *(a)* FF lands `landed^{tree} == reviewed^{tree}`, **or** *(b)* `origin/main` moved, the feature's own reviewed diff is unchanged (conflict resolutions that alter it are repairs for step 1), policy permits, and input reassessment ([iteration](references/iteration.md#rebase-and-evidence)) confirms every relevant input (incl. dependencies, build, tests, settings, authority, data, environment, runtime versions, deployment identity, timing, and policy) is demonstrably equivalent (state intervening commits and equivalence basis at close-out; re-test and return a repair diff to the closure reviewer for any changed or unknown input).
3. **CI / stand-in / missing gate:** verify terminal-green required CI on landed SHA. If no hosted CI exists, run the repo's own test/merge gate on landed commit and state explicitly **what it does not cover**. If **no repository test gate exists either**, hold and ask the owner rather than treating an ad-hoc check as CI.
4. **Worktree cleanup:** inspect with `node scripts/worktree-inventory.mjs` when available.
   - **Created from outer checkout:** after publication, CI/stand-in, and `merge --ff-only` of clean idle `main`, return outside and run `git -C <starting-checkout> worktree remove <path>` (never `--force`).
   - **Session started inside worktree:** defer **only** if persistent cwd is inside it and cannot leave — report `"deferred (session cwd)"` with path and removal command. Never force-remove dirty/untracked worktrees.
5. **Close:** echo Run Ledger summary (Finish Line, all landed SHAs, CI/stand-in, scenario outcomes, closure review agent ID/verdict, cleanup, residual gaps, lessons, cost). Complete host Goal.

## References

- [host-claude.md](references/host-claude.md) — Claude Code identity, card details, headless cap
- [host-antigravity.md](references/host-antigravity.md) — Antigravity CLI, hooks, state dir
- [contrarian-review.md](references/contrarian-review.md) — 2-part prompt & 12-area table
- [recovery.md](references/recovery.md) — parallel handoffs (no-repeat), successor Goals, `checkpoint.py`
- [iteration.md](references/iteration.md) — moved `main` / rebase equivalence, failed checks, shared resources
- [scenario-journal.md](references/scenario-journal.md) — scenario history & investigation records
