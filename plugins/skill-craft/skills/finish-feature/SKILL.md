---
name: finish-feature
description: Resume or deliver authorized work from a conversation under one durable Goal. Use for verified Git increments through publication and closure with Codex Goals, Claude Code /goal or a configured Antigravity loop.
version: 0.6.4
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

## Gate 0 — Post the Finish Line Early

Post these exact four lines at turn 1 (before planning or editing) and record them in the Run Ledger:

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
  - Combine the domain design check (use cases + independent challenge) with Step 4 under its review rules; **preserve domain pre-publication holds** (e.g., visible-default flags).
  - **The closure challenge MUST be a fresh independent agent (never reuse the plan reviewer); only repairs after a closure challenge return to that same closure reviewer.**
  - Embed Finish Line, landed SHA, CI/repo-gate result, scenario proof, and **closure review agent ID/verdict** inside the domain close-out card.

## Host Loop Rules (Read Every Reload)

| Host | Arm / Continue | Owner waits & blocks | Complete |
| --- | --- | --- | --- |
| **Claude Code** ([host-claude](references/host-claude.md)) | Active user `/goal` only (bare `/goal` counts). Else stay read-only and print the `/goal` line from `host-claude.md`. | Hold owner-only steps **inside an open `AskUserQuestion` card** with **work-continuing choices only** ("I did it, check again", "I have another request"). **Never offer "close", "accept as is", "waive", or "end goal"** — tell them to dismiss and run `/goal clear`. Reopen the card if they defer/waive in chat under a bare `/goal`. Headless (no card tool): list held steps as unmet + how to resume (never claim met); on rejected stop, reply in 1 line with **zero tool calls** so the cap triggers cleanly. | Stateless evaluator reads only chat. Settle pending submissions and **restate pre-compaction proof** (Run Ledger summary, landed SHAs, CI/stand-in, scenario outcomes, closure review ID). |
| **Codex** | Call `get_goal`; reuse matching active native Goal, or create one only on explicit request when none is outstanding. Never substitute a one-turn run or replace an unrelated Goal. `THREAD_ID`: native thread/session ID (`get_goal` or `CODEX_THREAD_ID`). `GOAL_CREATED_AT`: native Goal creation Unix epoch (or `date +%s`, captured once per Goal and recorded in the Run Ledger when `get_goal` is absent in `codex exec`). | Hold only dependent work; keep independent work moving. | Parent-only `update_goal` after all gates pass. |
| **Antigravity** ([host-antigravity](references/host-antigravity.md)) | `$SKILL_DIR/scripts/agy-goal-state.mjs` (`status`/`start`/`checkpoint`). On read-only requests, run `cancel` immediately if auto-armed. Never overwrite a paused Goal. | `pause --reason "..."` when blocked on owner; `resume` after answer. | Parent-only `complete --summary "..."` after clean worktree, ancestor/squash check (checkpoint `worktreeHeadSha` before removing the worktree, or complete before removing), and settled coordinator. |

## Unified Run Ledger & Coordinator

One private file outside tracked source: `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>.md` (`mkdir -m 0700`, `chmod 600`; no secrets). On resume/compaction, read it **first**.

```markdown
# Run Ledger · <THREAD_ID>-<GOAL_CREATED_AT> · finish-feature <frontmatter-version>
Finish Line: In: ... | Out: ... | Closes when: ... | Only you: ...
Worktree: <path> | Branch: <branch> | Base: <sha> | Starting checkout: <path>
## Obligations (target ~60 lines active; NEVER drop open items, unresolved findings, or failed/active receipts)
| ID | Status | Proof / Next Action |
## Reviews (fresh read-only)
| ID / Route | Plan revision and obligations covered | Verdict / open findings |
## Submissions
| Op | Target | SHA / Tree | Status | Receipt |
## History (archive settled/proven rows only)
```

Set `SKILL_DIR` to this loaded skill's base directory before invoking bundled scripts (never bare `scripts/...`, which can collide with a repository's own `./scripts/`). Use `$SKILL_DIR/scripts/checkpoint.py` **unless** the repo has a single **equivalent durable coordinator** providing **(1) single-flight pre-submit reservation, (2) durable pending state across crashes, and (3) post-outcome reconciliation**. A plain push script is **not** equivalent. Keep **dated corrections** and require **authoritative reconciliation** of partial writes/stale summaries before retry.

```text
python3 "$SKILL_DIR/scripts/checkpoint.py" --repo <path> --thread <id> --created <epoch> <init|show|reserve <gen> <op> <target> <sha>|settle <gen> <op> <target> <confirmed|not-submitted|failed> <evidence> [--reconciled]>
```
*(Labels for `--thread`, `<op>`, `<target>`, and `<evidence>` must match `^[A-Za-z0-9][A-Za-z0-9_.-]{0,159}$` — e.g. `origin-main`, never `/`.)*

## Core Invariants (Inlined)

Minimize **cost per completed feature** (parent, workers, reviews, retries, verification, cleanup). Optionally escalate to `$converge`, `$agentic-execution`, `$scoped-test`, or `$test-runner` for standalone deep convergence, complex selection, or remote CI preflight.

- **Simplify:** name the case that fails without each new mechanism; drop unsupported complexity.
- **Tiering:** primary session owns authority/scope/integration/closure. Standard/medium tier for bounded mapping & routine edits; judgment/high tier for subtle concurrency/security diagnosis and fresh read-only reviews. Depth = 1.
- **Strict verification:** map actual diff (plus config/indirect consumers) to named checks. **Never accept exit code 0 or aggregate totals if any required test was skipped, omitted, or unmatched — mark `INCOMPLETE` and resolve before landing. Within one attempt, a duplicate or late PASS never erases an observed FAIL.** On failure, diagnose linked evidence and run the smallest discriminating retry first, then due qualifying checks.
- **Completion states (never conflate):** distinguish `implementation complete` (local work done, branch confirmed unlanded), `published` (landed on remote `main` — **never implies verification**), `verified` (all required obligations proven on target revision/env or demonstrably carried over + fresh closure review before publication + cleanup done), and `genuinely blocked` (owner decision, auth boundary, or unresolvable blocker **after** checking feasible automated/synthetic equivalents). Never ask to waive a check before checking feasible synthetic/automated proof, and never pause for an owner nudge while authorized work remains.
- **Two-direction trace:** trace an accepted example and its closest refused counterpart through affected editors, saves, execution, and feedback; check retry eligibility after lost acknowledgement (committed vs uncommitted).

## Delivery Loop

1. **Isolate & confirm authority.** Verify repo, authority, remote `main`, merge route, and CI/repo-gate. **Publishing means landing on remote `main` and verifying CI/gate. Releases, production deploys, public-site edits, and messages to people require explicit authority unless a repo rule makes them routine; a yes covers only what it named (batch new asks).** Leave original checkout on `main`; inspect with `git worktree list --porcelain` (or `node "$SKILL_DIR/scripts/worktree-inventory.mjs"`); create worktree (`git worktree add --no-track -b <branch> <path> <remote>/main`) or reuse owned worktree. Init Run Ledger (+ `checkpoint.py` if needed).
2. **Ground.** Consult use cases, anti-use cases, specs, ADRs, and [scenario history](references/iteration.md#scenario-history-and-investigations). Surface settled-rule conflicts with IDs and alternatives; never silently override.
3. **Plan.** Fill obligations (actors, states, expected/forbidden outcomes, named checks) and apply the two-direction trace.
4. **Review (fresh read-only — challenge every new or materially changed plan BEFORE acting/editing).** Default for unchanged routine slices: 1 combined plan+docs review (unless composed domain skill already ran one) + **1 separate closure challenge** (always a **fresh** agent, never the plan reviewer). **A counterproposal that drops something the owner asked for is the owner's decision.** Re-review on material scope/design/authority changes; return closure repairs to that same closure reviewer. **Verify actual reviewer model/effort through session metadata when exposed (treat self-reports as unverified); no self-review substitution.**
   - **Before dispatch, check the Run Ledger, including after recovery.** One plan reviewer can cover overlapping memory, domain, docs and Step 4 obligations when all permit it. Count an existing review only for this Goal and unchanged decision, inputs and scope, with recorded proof of the required route, independence, case-first sequence, coverage and verdict. Carry open findings forward. If uncertain, obtain the missing review. Honor separate or additional challenges, required precommit checks and the fresh closure reviewer. Never infer acceptance from a sent message.
   - **Wait for the plan-review verdict BEFORE editing any file.**
   - **Primary (2-message `SendMessage` / subagent messaging):** Msg 1 neutral (objective, boundaries, candidate repo/worktree, raw source paths — **NO** plan, diff, or author conclusions → derive independent failure cases); after Msg 1 replies, send deferred Msg 2 (proposed plan/changes, coverage, prior findings, evidence, 3-question proportionality check) to that **same** reviewer against [contrarian review](references/contrarian-review.md) and all 12 areas ([standard](references/contrarian-review.md#let-the-scenario-determine-the-standard)) — **wait for Msg 2's verdict before editing**.
   - **Fallback (only when subagent messaging is unavailable):** write proposed plan/diff/evidence to `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>-plan.md` (`0700` dir / `0600` file, no secrets) and spawn one synchronous read-only reviewer instructed to read raw sources and **emit its independent failure-case list visibly in Turn 1 BEFORE opening that file**, then reconcile against [contrarian review](references/contrarian-review.md) and all 12 areas.
5. **Spike if needed.** Smallest isolated experiment (synthetic data, disposable env, pre-declared comparison, cleanup, stop rule). Keep spikes out of `main`.
6. **Build & prove.** Probe highest-risk cases early. Focused tests → docs → clean commit → exact SHA/tree checks (refusals, retries, concurrency, recovery, terminal async, no duplicate effects). Keep failed attempts in Run Ledger.
7. **Land.** For multi-slice Goals, intermediate slices use plan review + candidate/CI gates; run the **fresh independent challenge to closure** **once** on the integrated diff before the **final** slice lands (unless an earlier slice is hard to reverse). Land via approved FF/PR/queue ([recovery](references/recovery.md)); branch push or open PR alone is unfinished.

## Close Once

1. **Pre-land closure challenge:** fresh read-only reviewer gets Goal, specs, docs, accepted findings, exact candidate diff, and evidence. Run it before hard-to-reverse landings too; if nothing is left to land, review the landed revision. Repairs return to that **same** closure reviewer (**if it cannot be resumed, e.g. after compaction, give a fresh reviewer its prior report and the repair diff**). A merge changing the reviewed diff is a repair. After "close", list minor findings or fix only those marked no-second-look; **mandatory candidate checks still run even after a no-second-look minor fix.**
2. **Pre-land carryover:** when `main` or the branch moved since testing, run `node "$SKILL_DIR/scripts/evidence-diff.mjs" --repo <path> --tested <sha> --json` (post-land, pass pre-land `--old-base`/`--new-base` such as Run Ledger Base and pre-merge `onto`; never post-land `origin/main`). Reuse prior closure review and exact-candidate proof on *(a)* `SAME_COMMIT` / `IDENTICAL_TREE` (`landed^{tree} == reviewed^{tree}`), or *(b)* `MAIN_MOVED_FEATURE_UNCHANGED` (`provesEquivalence: false`) only when the feature's reviewed diff is unchanged, policy permits, and input reassessment ([iteration](references/iteration.md#rebase-and-evidence)) confirms every relevant input (dependencies, build, tests, settings, authority, data, env, runtime versions, deployment identity, timing, policy) is demonstrably equivalent (state intervening commits and basis at close-out). Treat `FEATURE_CHANGED`, `DIRTY_WORKTREE`, or `UNKNOWN_REV` as requiring candidate verification and returning any repair diff to the closure reviewer.
3. **CI / stand-in / missing gate:** verify terminal-green required CI on landed SHA. If no hosted CI exists, run the repo's own test/merge gate on landed commit and state explicitly **what it does not cover**. If **no repository test gate exists either**, hold and ask the owner rather than treating an ad-hoc check as CI.
4. **Worktree cleanup:** inspect with `node "$SKILL_DIR/scripts/worktree-inventory.mjs"` when available. Record a final `checkpoint` (capturing `worktreeHeadSha`) before removing the worktree on Antigravity.
   - **Created from outer checkout:** after publication, CI/stand-in, and `merge --ff-only` of clean idle `main`, return outside and run `git -C <starting-checkout> worktree remove <path>` (never `--force`).
   - **Session started inside worktree:** defer **only** if persistent cwd is inside it and cannot leave — report `"deferred (session cwd)"` with path and removal command. Never force-remove dirty/untracked worktrees.
5. **Close:** verify any owner-facing command or path works in the checkout the owner uses (fast-forward clean idle `main` first). Weave the required facts from the Run Ledger into one owner-facing answer (Finish Line, completion state, all landed SHAs, CI/stand-in, scenario outcomes with revision/env/actor, closure review agent ID/verdict, cleanup, residual gaps, lessons, cost). Complete host Goal.

### Write the close-out for the owner

Build one response from the existing ledger and evidence. Use the domain card when present. Its sections count toward these requirements. No extra recap.

1. **Lead with the result against the goal.** In one or two short sentences, give the concrete effect, completion state and decisive implication, limit or owner action. For fixes, start with the behavior that changed. For research, give the finding against the target and explain uncertainty. Preserve the recorded study status (e.g. “concluded”). A passed review alone never upgrades it to “verified”. Omit software delivery fields for research-only work.

   **Keep the insight within the answer.** Give the discovery that changes confidence or action and the technical reason it matters. When a real alternative could change the decision, say what tipped the choice or remains disputed. Separate observation from inference. Preserve the distinction between a demonstration and a proposal. Use these details instead of process narration. For a brief follow-up, keep the key finding when known. Stop when the question is answered.
2. **For a genuine block**, use only **genuinely blocked** as the completion state. Start directly with **Genuinely blocked.** Omit any “Done and shipped” heading even in a domain card. That opening fulfills the section. Lead with the blocker, who can clear it and what you will verify next. Report any local progress separately. Keep the unblock and retry together as one action. Keep a missing remote result in the opening only. Never infer branch state or whether anyone checked. Do not repeat it in proof or add it to Open unless separately required.

   Example opening when local work exists and this run made no submission: “**Genuinely blocked.** Please restore test access so I can rerun the acceptance check. The fix is local at `<revision>`. This run submitted nothing. Publication unknown pending a remote main check.” Use only supported facts.
3. **Extract proof before writing recommendations.** Keep proof already given in the opening or explanation there. For remaining evidence, use one compact line per scope. Group checks only when their recorded statuses match. Separate explicit non-execution from unknown status:

   **[Scope tested]** — [observed result, revision, environment and actor]

   Copy facts and outcome names from the matching records. Keep reported outcomes distinct from independently verified ones, and tested revisions distinct from landed ones. Preserve counts, units and denominators exactly. Never infer a total from a pass count. Keep skips, failures and uncertainty visible. State live behavior only from live observations. For offline-only work, say “offline only” and stop there. A missing result establishes neither success, failure nor omission. Group shared qualifications and missing required facts once (“not supplied”). Omit irrelevant fields. Link long logs.
4. **Give direction.** Source required actions exclusively from open obligations. A missing record or an unrun check alone creates no task. Mention live testing as required only when an explicit obligation says so. Keep conditional gates conditional and future publication subject to authorization and passing gates. For each optional item, rank separately and recommend do now, defer with a trigger, or drop. Give the reason. Preserve scope, exclusions and decision tiers. Keep unrelated failures separate. Do not guess their revision or change what was counted. Mark unassessed risks or effort unknown. Never invent decisions, vetoes or work to fill sections. Say when nothing is needed from the owner.
5. **Edit for scanning.** Give each fact once. Remove repeated numbers, decisions and caveats, empty headings and commentary about reporting rules. Preserve required domain sections. Use short paragraphs, descriptive headings for distinct topics and sparse emphasis.

   **Illustrate when it saves the reader work.** For diverging metrics or parallel changes, make the labeled lines the opening itself (before → after, with target or consequence). Skip the recap above them. Preserve units and denominators. Use narrow tables for larger comparisons. Keep simple answers in prose. For a branching decision, use a short text flow when clearer. Replace the corresponding prose. Make the labels readable as plain text. Keep the takeaway and decisive caveat visible. Show only supported states and links. Keep independent trends separate. Never invent a “before”, imply unsupported causation or turn a proposal into observed behavior. Label hypothetical examples. If a richer illustration would clarify something that cannot fit cleanly inline, briefly offer a specific view of supported relationships and why it helps, without generating it or waiting for a reply. Skip decorative visuals and routine offers.

   Aim for a few lines for simple work, 100–220 words for a feature and up to 350 for complex findings. Use fewer when sufficient. Exceed these guides whenever needed to preserve evidence, caveats or domain obligations.

## References

- [host-claude.md](references/host-claude.md) — Claude Code identity, card details, headless cap
- [host-antigravity.md](references/host-antigravity.md) — Antigravity CLI, hooks, state dir
- [contrarian-review.md](references/contrarian-review.md) — 2-part prompt & 12-area table
- [recovery.md](references/recovery.md) — parallel handoffs (no-repeat), successor Goals, `checkpoint.py`
- [iteration.md](references/iteration.md) — moved `main` / rebase equivalence, failed checks, shared resources, scenario history & investigations
