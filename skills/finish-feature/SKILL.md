---
name: finish-feature
description: Resume or deliver authorized work from a conversation under one durable Goal. Use for verified Git increments through publication and closure with Codex Goals, Claude Code /goal or a configured Antigravity loop.
version: 0.9.4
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

## Gate 0 — Set the Finish Line

On turn 1 before planning or editing, lead with the intended outcome and why it matters. Cover scope, exclusions, proof of completion (checks, target revision and CI or repo gate) and whether anything is needed from the owner. Record all four in the private Run Ledger. Codex and Antigravity use ordinary prose. Keep the form private. No added approval step. Claude Code still posts these exact lines and repeats them with results at closing:

```text
In: <what will be delivered>
Out: <what will not>
Closes when: <each check, target revision, and CI or repo test-gate stand-in>
Only you: <owner-only steps, or "nothing">
```

Omitted scope ("to conclude") covers established active commitments; explicit narrower scope wins. Discussion grants no delivery authority. **Out-of-scope findings** are recorded once separately and never widen scope, add issues, reviews, or tests. **Neither items you listed as open, separate, or optional nor unapproved designs enter scope unless the owner asks; a rejected stop never widens scope.** Requested work, caused regressions, and missing proof stay in scope.

### Throughout the conversation

Use your normal voice and judgment, respecting explicit owner, domain and host requirements. When the stakes warrant it, explain the technical risk up front. Share discoveries as they happen, including the reason they change your judgment. Favor one concrete insight over a list of activities. Keep coordination and bookkeeping private unless required or material. Do not promise unestablished behavior. For a direct follow-up, answer just that question.

Use a compact comparison or text flow when it explains the change more clearly than prose. Keep caveats visible. Label examples and never invent a prior state or causal link. When a richer illustration would help, offer that specific view without starting extra work or waiting for a reply.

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
| **Codex** | At intake, handoff and resume call `get_goal`. Apply [Codex Goal checks](references/recovery.md#codex-goal-checks). Reuse only a matching active Goal. Create once only on explicit request with confirmed absent or completed predecessor. Never substitute a one-turn run or replace unfinished work. `THREAD_ID`: native thread/session ID (`get_goal` or `CODEX_THREAD_ID`). `GOAL_CREATED_AT`: native Goal creation Unix epoch (or `date +%s`, captured once per Goal and recorded in the Run Ledger when `get_goal` is absent in `codex exec`). | Hold dependent work only. Never infer reactivation from a message. Pause only on explicit user request. | Parent only. Recheck identity and status before `update_goal`, then verify the receipt. |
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
python3 "$SKILL_DIR/scripts/checkpoint.py" --repo <path> --thread <id> --created <epoch> <init|show|reserve <gen> <op> <target> <sha>|settle <gen> <op> <target> <confirmed|not-submitted|failed> <evidence> [--reconciled] [--expect-reservation FILE]>
```
*(Labels for `--thread`, `<op>`, `<target>`, and `<evidence>` must match `^[A-Za-z0-9][A-Za-z0-9_.-]{0,159}$` — e.g. `origin-main`, never `/`.)*

Keep the private output of each successful reservation before dispatch. Use it with `settle --expect-reservation FILE`. On upgrade, missing helper or lost reply, [recover the original operation](references/recovery.md#plugin-replacement) through the trusted active installation. **Never repeat an external action to repair bookkeeping.**

## Core Invariants (Inlined)

Minimize **cost per completed feature** (parent, workers, reviews, retries, verification, cleanup). Optionally escalate to `$converge`, `$agentic-execution`, `$scoped-test`, or `$test-runner` for standalone deep convergence, complex selection, or remote CI preflight.

- **Simplify:** name the case that fails without each new mechanism; drop unsupported complexity.
- **Tiering:** primary session owns authority/scope/integration/closure. Standard/medium tier for bounded mapping & routine edits; judgment/high tier for subtle concurrency/security diagnosis and fresh read-only reviews. Depth = 1.
- **Strict verification:** map actual diff (plus config/indirect consumers) to named checks. **Never accept exit code 0 or aggregate totals if any required test was skipped, omitted, or unmatched — mark `INCOMPLETE` and resolve before landing. Within one attempt, a duplicate or late PASS never erases an observed FAIL.** On failure, diagnose linked evidence and run the smallest discriminating retry first, then due qualifying checks.
- **Completion states (never conflate):** distinguish `implementation complete` (local work done, branch confirmed unlanded), `published` (landed on remote `main` — **never implies verification**), `verified` (all required obligations proven on target revision/env or demonstrably carried over + fresh closure review before publication + cleanup done), and `genuinely blocked` (owner decision, auth boundary, or unresolvable blocker **after** checking feasible automated/synthetic equivalents). Never ask to waive a check before checking feasible synthetic/automated proof, and never pause for an owner nudge while authorized work remains.
- **Two-direction trace:** trace an accepted example and its closest refused counterpart through affected editors, saves, execution, and feedback; check retry eligibility after lost acknowledgement (committed vs uncommitted).

## Delivery Loop

At each meaningful iteration, privately compare progress and new evidence with the goal. On resume or after a milestone, ask yourself “What changed, and which unproven acceptance condition could my next action settle?” Does the plan still fit? What could invalidate the next costly step? Choose the least costly safe action that advances the goal, preserving required checks and re-reviewing material plan changes. Surface consequential discoveries or changes of direction. Unchanged waits and routine tool calls need no audit or extra polling.

1. **Isolate & confirm authority.** Verify repo, authority, remote `main`, merge route, and CI/repo-gate. **Publishing means landing on remote `main` and verifying CI/gate. Releases, production deploys, public-site edits, and messages to people require explicit authority unless a repo rule makes them routine; a yes covers only what it named (batch new asks).** Leave original checkout on `main`; inspect with `git worktree list --porcelain` (or `node "$SKILL_DIR/scripts/worktree-inventory.mjs"`); create worktree (`git worktree add --no-track -b <branch> <path> <remote>/main`) or reuse owned worktree. Init Run Ledger (+ `checkpoint.py` if needed).
2. **Ground.** Consult use cases, anti-use cases, specs, ADRs, and [scenario history](references/iteration.md#scenario-history-and-investigations). Surface settled-rule conflicts with IDs and alternatives; never silently override. Even for backend work, ask what the user will see and do next. Would a UI change help? Keeping the current design is valid. Flag adjacent improvements separately. Flag substantial unresolved UI layout decisions where comparing drafts could change the plan.
3. **Plan.** Fill obligations (actors, states, expected/forbidden outcomes, named checks) and apply the two-direction trace.
   - **Visual storyboard pilot.** When the view matters, plan to reuse a safe baseline or capture one after review and before product edits if available. During verification, add screenshots only where a transition clarifies the task, such as a refusal, recovery or verified result. Reuse domain captures. Link the sequence in the private ledger with short captions, actor, surface, state and revision. Distinguish mockups, fixtures and live observations. Flag mismatched inputs. Use authorized, sanitized evidence that survives cleanup. Never capture sensitive content or publish images by default. If unavailable, describe the observation and gap. Preserve all required checks.
4. **Review (fresh read-only — challenge every new or materially changed plan BEFORE acting/editing).** Default for unchanged routine slices: 1 combined plan+docs review (unless composed domain skill already ran one) + **1 separate closure challenge** (always a **fresh** agent, never the plan reviewer). Prefer a configured cross-family reviewer when available (falling back on unavailability, nonzero exit, empty output, or timeout — record substitution and never credit a failed run), pass read-only explicitly, honor runner effort defaults, and avoid repeat-until-clean loops on unchanged revisions. For async/shared-checkout reviews, pass an isolated snapshot directory (dirty+untracked, no escaping symlinks) as working directory; on an idle synchronous worktree, pass live paths directly. **A counterproposal that drops something the owner asked for is the owner's decision.** Re-review on material scope/design/authority changes; return closure repairs to that same closure reviewer. **Verify actual reviewer model/effort through session metadata when exposed (treat self-reports as unverified); no self-review substitution.**
   - **Before dispatch, check the Run Ledger, including after recovery.** One plan reviewer can cover overlapping memory, domain, docs and Step 4 obligations when all permit it. Count an existing review only for this Goal and unchanged decision, inputs and scope, with recorded proof of the required route, independence, case-first sequence, coverage and verdict. Carry open findings forward. If uncertain, obtain the missing review. Honor separate or additional challenges, required precommit checks and the fresh closure reviewer. Never infer acceptance from a sent message.
   - **Wait for the plan-review verdict BEFORE editing any file.**
   - **Primary (2-message `SendMessage` / subagent messaging):** Msg 1 neutral (objective, boundaries, candidate repo/worktree, raw source paths — **NO** plan, diff, or author conclusions → derive independent failure cases); after Msg 1 replies, send deferred Msg 2 (proposed plan/changes, coverage, prior findings, evidence, 3-question proportionality check) to that **same** reviewer against [contrarian review](references/contrarian-review.md) and all 12 areas ([standard](references/contrarian-review.md#let-the-scenario-determine-the-standard)) — **wait for Msg 2's verdict before editing**.
   - **Fallback (when subagent messaging is unavailable or the chosen cross-family reviewer cannot resume):** write proposed plan/diff/evidence to `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>-plan.md` (`0700` dir / `0600` file, no secrets) and spawn one synchronous read-only reviewer instructed to read raw sources and **emit its independent failure-case list visibly in Turn 1 BEFORE opening that file**, then reconcile against [contrarian review](references/contrarian-review.md) and all 12 areas.
5. **Spike if needed.** Smallest isolated experiment (synthetic data, disposable env, pre-declared comparison, cleanup, stop rule). Keep spikes out of `main`.
   - For a flagged UI decision, prefer `compare-ui` over a single draft after the experiment review. Let an equivalent domain step run it once. Reuse its matching evidence. Skip routine fixes and settled layouts. If unavailable, report the gap and retain the existing safe path. The blind selection does not replace Step 4 review of a materially changed proposal or fresh closure.
6. **Build & prove.** Probe highest-risk cases early. Before each costly build or run, [check what could invalidate it](references/adaptive-testing.md#before-expensive-work), even between closure reviews. Update one run list using scoped-test or the repository equivalent. On repair, change only affected diagnostics and reopen uncertain dependencies. When closure is due under Step 7, start the [coverage challenge](references/adaptive-testing.md) before qualification within that same review. Before freezing the final candidate, compare actual behavior with the original goal and accepted changes. Check affected use cases, refusals, recovery and relevant docs against the evidence. Update and verify affected guidance and scenario history within authority. Preserve settled policy, flag unresolved gaps and revisit affected checks after changes. Focused tests → docs → clean commit → exact SHA/tree checks (refusals, retries, concurrency, recovery, terminal async, no duplicate effects). Keep failed attempts in Run Ledger.
7. **Land.** For multi-slice Goals, intermediate slices use plan review + candidate/CI gates; run the **fresh independent challenge to closure** **once** on the integrated diff before the **final** slice lands (unless an earlier slice is hard to reverse). For visible changes, have that reviewer challenge whether the user can understand the outcome and act or recover. Compare available views with actual interaction, accessibility and side-effect evidence. Screenshots alone cannot establish those behaviors. Land via approved FF/PR/queue ([recovery](references/recovery.md)); branch push or open PR alone is unfinished.

## Close Once

1. **Pre-land closure challenge:** when ready to finish, snapshot known gaps and intended decision in the private Run Ledger. Continue with the one fresh read-only coverage reviewer for the whole Goal, including earlier slices and non-code commitments. Follow [closure reconstruction](references/contrarian-review.md#closure-reconstruction). Give the reviewer the Goal and relevant owner turns in order via accessible chat references or sanitized excerpts. Have it derive obligations before sharing your assessment, specs reconciliation, accepted findings, exact candidate diff and evidence. Preserve access to original specs and docs throughout. Run it before hard-to-reverse landings too; if nothing is left to land, review the landed revision. Repairs return to that **same** closure reviewer (**if it cannot be resumed, e.g. after compaction, give a fresh reviewer its prior report and the repair diff**). A merge changing the reviewed diff is a repair. After "close", list minor findings or fix only those marked no-second-look; **mandatory candidate checks still run even after a no-second-look minor fix.**
2. **Pre-land carryover:** when `main` or the branch moved since testing, run `node "$SKILL_DIR/scripts/evidence-diff.mjs" --repo <path> --tested <sha> --json` (post-land, pass pre-land `--old-base`/`--new-base` such as Run Ledger Base and pre-merge `onto`; never post-land `origin/main`). Reuse prior closure review and exact-candidate proof on *(a)* `SAME_COMMIT` / `IDENTICAL_TREE` (`landed^{tree} == reviewed^{tree}`), or *(b)* `MAIN_MOVED_FEATURE_UNCHANGED` (`provesEquivalence: false`) only when the feature's reviewed diff is unchanged, policy permits, and input reassessment ([iteration](references/iteration.md#rebase-and-evidence)) confirms every relevant input (dependencies, build, tests, settings, authority, data, env, runtime versions, deployment identity, timing, policy) is demonstrably equivalent (state intervening commits and basis at close-out). Treat `FEATURE_CHANGED`, `DIRTY_WORKTREE`, or `UNKNOWN_REV` as requiring candidate verification and returning any repair diff to the closure reviewer.
3. **CI / stand-in / missing gate:** verify terminal-green required CI on landed SHA. If no hosted CI exists, run the repo's own test/merge gate on landed commit and state explicitly **what it does not cover**. If **no repository test gate exists either**, hold and ask the owner rather than treating an ad-hoc check as CI.
4. **Worktree cleanup:** inspect with `node "$SKILL_DIR/scripts/worktree-inventory.mjs"` when available. Record a final `checkpoint` (capturing `worktreeHeadSha`) before removing the worktree on Antigravity.
   - **Created from outer checkout:** after publication, CI/stand-in, and `merge --ff-only` of clean idle `main`, return outside and run `git -C <starting-checkout> worktree remove <path>` (never `--force`).
   - **Session started inside worktree:** defer **only** if persistent cwd is inside it and cannot leave — report `"deferred (session cwd)"` with path and removal command. Never force-remove dirty/untracked worktrees.
5. **Close:** verify any owner-facing command or path works in the checkout the owner uses (fast-forward clean idle `main` first). Weave the required facts from the Run Ledger into one owner-facing answer (Finish Line, completion state, all landed SHAs, CI/stand-in, scenario outcomes with revision/env/actor, closure review agent ID/verdict, cleanup, residual gaps, lessons, cost). Briefly say what the challenge changed and the proof, or what it confirmed without a change. Flag material limits. Complete the matching host Goal under its rules. Report unconfirmed host closure separately from verified delivery.

### Report the outcome

Explain what changed, what was achieved against the goal and why it matters. Illustrate before and after when clearer. For a storyboard, show the most useful safe comparison or short sequence and explain what changed for the user. Include material documentation changes or gaps and any remaining risk or owner decision. Keep the key insight and evidence in the answer. Use only facts from this task. Group related proof and remove repetition. Honor any required domain card once. For research, lead with findings against the target and attribution limits. Preserve recorded status and remaining commitments. A passed review alone cannot upgrade a study to verified. Omit inapplicable delivery fields.

Separate observations, inferences and proposals. Keep reported and independently verified results distinct. Tie checks to the right actor, environment and revision, separating tested, reviewed and landed changes. Say “offline only” where applicable. Preserve counts, units, denominators, skips and failures. Never infer a total from passes, live behavior from offline results, or an omission or obligation from missing evidence. State required unknowns together. Link lengthy logs.

On a genuine block, lead with **genuinely blocked**, who can unblock it and what you will verify next. Keep the unblock and retry together and any later steps conditional on success. This replaces any success heading. Describe local progress separately, without a second completion label. Keep uncertain publication in the opening only. Say when this run submitted nothing only if known. If publication is unknown, name the check that would establish it without assuming branch state or whether anyone checked.

Only open obligations require action. Preserve authorization, conditions, exclusions and decision rights. Separate unrelated failures and preserve what was counted. Give each optional item a reasoned disposition (act, defer with trigger or drop), honoring domain ranking and benefit, risk and effort requirements without expanding scope. Mark unknown risk or effort honestly. Never manufacture work or decisions.

## References

- [host-claude.md](references/host-claude.md) — Claude Code identity, card details, headless cap
- [host-antigravity.md](references/host-antigravity.md) — Antigravity CLI, hooks, state dir
- [contrarian-review.md](references/contrarian-review.md) — 2-part prompt & 12-area table
- [recovery.md](references/recovery.md) — parallel handoffs (no-repeat), successor Goals, `checkpoint.py`
- [iteration.md](references/iteration.md) — moved `main` / rebase equivalence, failed checks, shared resources, scenario history & investigations
