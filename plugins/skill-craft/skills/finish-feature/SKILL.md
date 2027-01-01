---
name: finish-feature
description: Resume or deliver authorized work from a conversation under one durable Goal. Use for verified Git increments through publication and closure with Codex Goals, Claude Code /goal or a configured Antigravity loop.
version: 0.9.7
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: script-backed
---

# Finish a feature under one Goal

Deliver authorized work under one durable Goal (**Codex Goals**, **Claude Code `/goal`**, or **configured Antigravity loop**); stay read-only on other hosts.

## Gate 0 — Set the Finish Line

Turn 1 (before planning/editing): state the intended outcome and why it matters, covering scope, exclusions, proof of completion (checks, target revision, CI/repo gate), and owner-only steps. Record all four in the private Run Ledger. Codex/Antigravity use prose; keep the form private (no added approval step). Claude Code posts these exact lines and repeats them with results at closing:

```text
In: <what will be delivered>
Out: <what will not>
Closes when: <each check, target revision, and CI or repo test-gate stand-in>
Only you: <owner-only steps, or "nothing">
```

Omitted scope ("to conclude") covers established active commitments; narrower explicit scope wins. Discussion grants no delivery authority. Record **out-of-scope findings** once separately; never widen scope or add issues, reviews, or tests. **Self-listed open, separate, or optional items and unapproved designs never enter scope unless the owner asks; a rejected stop never widens scope.** Requested work, caused regressions, and missing proof stay in scope.

### Throughout

Use your normal voice within owner, domain, and host rules. Lead with technical risk when warranted; share discoveries as they happen and why they shift judgment, preferring one concrete insight over an activity list. Keep coordination and bookkeeping private unless required/material. Never promise unestablished behavior. For a direct follow-up, answer just that question. Use compact comparisons/text flows when clearer; show caveats, label examples, never invent prior states/causal links. Offer richer illustrations without starting extra work or waiting.

## Domain Skill Composition

- **Loop-owning harness** (e.g., ShipLoop): keep its coordinator; **never** wrap.
- **Domain workflow skill** (no Goal loop, e.g., `repo-flow`): domain owns intake, design docs, scoped tests, landing, and close-out card; `finish-feature` owns the Goal envelope (Finish Line, worktree, Run Ledger, closure gate, Goal exit).
  - Merge domain design check (use cases + independent challenge) into Step 4; **keep domain pre-publication holds** (e.g., visible-default flags).
  - **Closure challenge = fresh independent agent (never the plan reviewer); only closure repairs return to it.**
  - Put Finish Line, landed SHA, CI/repo-gate, scenario proof, and **closure review agent ID/verdict** in the domain close-out card.

## Host Loop Rules (Read Every Reload)

| Host | Arm / Continue | Owner waits & blocks | Complete |
| --- | --- | --- | --- |
| **Claude Code** ([host-claude](references/host-claude.md)) | Active user `/goal` only (bare counts). Else stay read-only; print `host-claude.md`'s `/goal` line. | Hold owner-only steps in an open `AskUserQuestion` card with **work-continuing choices only** ("I did it, check again", "I have another request"). **Never offer "close", "accept as is", "waive", or "end goal"** — point to dismiss + `/goal clear`. Reopen if deferred/waived in chat under bare `/goal`. Headless (no card tool): list held steps unmet + resume steps (never claim met); on rejected stop, reply in 1 line, **zero tool calls**, so cap triggers cleanly. | Stateless evaluator sees chat only. Settle pending submissions; **restate pre-compaction proof** (ledger summary, landed SHAs, CI/stand-in, scenario outcomes, closure review ID). |
| **Codex** | Intake/handoff/resume: `get_goal` + [Codex Goal checks](references/recovery.md#codex-goal-checks). Reuse only matching active Goal. Create once on explicit request w/ confirmed absent/completed predecessor; never substitute one-turn run or replace unfinished work. `THREAD_ID`: native thread/session ID (`get_goal`/`CODEX_THREAD_ID`). `GOAL_CREATED_AT`: native Goal Unix epoch (or `date +%s` once per Goal in ledger when `get_goal` is absent in `codex exec`). | Hold dependent work only; never infer reactivation from a message; pause only on explicit request. | Parent only: recheck identity/status before `update_goal`, verify receipt. |
| **Antigravity** ([host-antigravity](references/host-antigravity.md)) | `$SKILL_DIR/scripts/agy-goal-state.mjs` (`status`/`start`/`checkpoint`). Read-only request: `cancel` immediately if auto-armed. Never overwrite paused Goal. | `pause --reason "..."` on owner block; `resume` after answer. | Parent-only `complete --summary "..."` after clean worktree, ancestor/squash check (`checkpoint` `worktreeHeadSha` first, or complete before removal), and settled coordinator. |

## Unified Run Ledger & Coordinator

One private file outside tracked source: `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>.md` (`mkdir -m 0700`, `chmod 600`; no secrets). Read it **first** on resume/compaction.

```markdown
# Run Ledger · <THREAD_ID>-<GOAL_CREATED_AT> · finish-feature <frontmatter-version>
Finish Line: In: ... | Out: ... | Closes when: ... | Only you: ...
Worktree: <path> | Branch: <branch> | Base: <sha> | Starting checkout: <path>
## Obligations (~60 lines active; NEVER drop open, unresolved, or failed/active rows)
| ID | Status | Proof / Next Action |
## Reviews (fresh read-only)
| ID / Route | Plan rev & obligations | Verdict / open findings |
## Submissions
| Op | Target | SHA / Tree | Status | Receipt |
## History (settled/proven rows only)
```

Set `SKILL_DIR` to this skill's loaded base dir (never bare `scripts/...`, which can collide with repo `./scripts/`). Use `$SKILL_DIR/scripts/checkpoint.py` unless the repo has a single **equivalent durable coordinator**: **(1) single-flight pre-submit reservation, (2) crash-durable pending state, (3) post-outcome reconciliation**. Plain push scripts are **not** equivalent. Keep **dated corrections** and require **authoritative reconciliation** of partial writes/stale summaries before retry.

```text
python3 "$SKILL_DIR/scripts/checkpoint.py" --repo <path> --thread <id> --created <epoch> <init|show|reserve <gen> <op> <target> <sha>|settle <gen> <op> <target> <confirmed|not-submitted|failed> <evidence> [--reconciled] [--expect-reservation FILE]>
```
*(Labels `--thread`, `<op>`, `<target>`, `<evidence>`: `^[A-Za-z0-9][A-Za-z0-9_.-]{0,159}$`, e.g. `origin-main`, never `/`.)*

Save each reservation's private output before dispatch; pass it via `settle --expect-reservation FILE`. On upgrade, missing helper, or lost reply, [recover the original op](references/recovery.md#plugin-replacement) via the trusted active install. **Never repeat an external action to repair bookkeeping.**

## Core Invariants (Inlined)

Minimize **cost per completed feature** (parent, workers, reviews, retries, verification, cleanup). Escalate optionally to `$converge`, `$agentic-execution`, `$scoped-test`, or `$test-runner` for deep convergence, complex selection, or remote CI preflight.

- **Simplify:** name the case failing without each new mechanism; drop unsupported complexity.
- **Tiering:** parent owns authority/scope/integration/closure. Standard/medium tier for bounded mapping/routine edits; judgment/high tier for subtle concurrency/security diagnosis and fresh read-only reviews. Depth = 1.
- **Strict verification:** map diff (+ config/indirect consumers) to named checks. **Exit 0 or totals with any required test skipped/omitted/unmatched = `INCOMPLETE` (resolve before landing). Same attempt: late/duplicate PASS never erases FAIL.** Diagnose linked evidence; run smallest discriminating retry, then due qualifying checks.
- **Completion states (never conflate):** `implementation complete` (local done, branch confirmed unlanded), `published` (on remote `main`; **never implies verification**), `verified` (required obligations proven on target rev/env or demonstrably carried over + fresh pre-land closure review + cleanup done), `genuinely blocked` (owner decision, auth boundary, or unresolvable blocker **after** checking feasible automated/synthetic proof). Never ask to waive before checking synthetic/automated proof; never pause for an owner nudge while authorized work remains.
- **Two-direction trace:** trace accepted + closest refused case through editors, saves, execution, feedback; check retry eligibility after lost ack (committed vs uncommitted).

## Delivery Loop

Each meaningful iteration, compare progress/evidence to the goal privately. On resume or milestone ask: "What changed, which unproven condition can my next action settle?" Does the plan fit? What could invalidate the next costly step? Take the cheapest safe step, keeping required checks and re-reviewing material plan changes. Surface consequential discoveries or shifts. Unchanged waits/routine calls need no audit or extra polling.

1. **Isolate & authority.** Verify repo, authority, remote `main`, merge route, CI/gate. **Publishing = remote `main` + CI/gate verified. Releases, prod deploys, public-site edits, and messages to people need explicit authority unless a repo rule makes them routine; a yes covers only what it named (batch new asks).** Keep original checkout on `main`; inspect via `git worktree list --porcelain` (or `node "$SKILL_DIR/scripts/worktree-inventory.mjs"`); create (`git worktree add --no-track -b <branch> <path> <remote>/main`) or reuse owned worktree. Init ledger (+ `checkpoint.py` if needed).
2. **Ground.** Check use cases, anti-use cases, specs, ADRs, [scenario history](references/iteration.md#scenario-history-and-investigations). Surface settled-rule conflicts with IDs/alternatives; never silently override. Even for backend work, ask what users see/do next and if a UI change helps (keeping current design is valid). Flag adjacent improvements separately and substantial unresolved UI layouts where comparing drafts could shift the plan.
3. **Plan.** List obligations (actors, states, expected/forbidden outcomes, named checks); run two-direction trace.
   - **Visual storyboard pilot.** When view matters, reuse a safe baseline or capture one post-review, pre-edit if available. Add verification screenshots only for clarifying transitions (refusal, recovery, verified result); reuse domain captures. Link in ledger w/ captions, actor, surface, state, rev. Separate mockups, fixtures, and live observations; flag mismatched inputs. Use sanitized, authorized evidence surviving cleanup; no sensitive captures or default image publishing. If unavailable, note gap; keep required checks.
4. **Review (fresh read-only — challenge new/materially changed plans BEFORE acting/editing).** Routine unchanged slice: 1 combined plan+docs review (unless composed domain skill ran one) + **1 separate closure challenge** (always **fresh**, never plan reviewer). Prefer configured cross-family reviewer; fall back on unavailability, nonzero exit, empty output, or timeout (record substitution and reason; never credit failed run). Pass read-only explicitly, honor runner effort defaults, skip repeat-until-clean loops on unchanged revs. Async/shared-checkout: isolated snapshot dir (dirty+untracked, no escaping symlinks) as cwd; idle sync worktree: live paths. **A counterproposal dropping an owner ask is the owner's decision.** Re-review material scope/design/authority changes; return closure repairs to that same closure reviewer. **Verify actual model/effort via session metadata when exposed (self-reports unverified); no self-review.**
   - **Check ledger before dispatch (incl. after recovery).** One plan reviewer may cover overlapping memory, domain, docs, and Step 4 duties when all permit. Reuse only for this Goal w/ unchanged decision/inputs/scope and recorded proof of route, independence, case-first sequence, coverage, verdict; carry open findings. Uncertain → run missing review. Keep separate/additional challenges, required precommit checks, and fresh closure reviewer. Never infer acceptance from a sent message.
   - **Wait for plan-review verdict BEFORE editing any file.** Both routes apply [contrarian review](references/contrarian-review.md) and all 12 areas ([standard](references/contrarian-review.md#let-the-scenario-determine-the-standard)):
   - **Primary (2-message `SendMessage`/subagent):** Msg 1 neutral (objective, boundaries, repo/worktree, raw paths — **NO** plan/diff/conclusions → independent failure cases). After reply, send Msg 2 (plan/changes, coverage, prior findings, evidence, 3-question proportionality check) to that **same** reviewer; **wait for verdict before editing**.
   - **Fallback (no messaging, or cross-family can't resume):** write plan/diff/evidence to `$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>-plan.md` (`0700`/`0600`, no secrets); spawn sync read-only reviewer to read raw sources and **emit independent failure cases visibly in Turn 1 BEFORE opening that file**, then reconcile.
5. **Spike if needed.** Smallest isolated experiment (synthetic data, disposable env, pre-declared comparison, cleanup, stop rule); keep off `main`.
   - Flagged UI decision: prefer `compare-ui` over one draft post-experiment-review (domain step runs it once; reuse matching evidence; skip routine/settled layouts; if unavailable, note gap and keep safe path). Blind selection doesn't replace Step 4 review of a materially changed proposal or fresh closure.
6. **Build & prove.** Probe highest-risk cases early. Before costly builds/runs, [check invalidators](references/adaptive-testing.md#before-expensive-work) (even between closure reviews). Keep one run list (scoped-test or equivalent). On repair, touch affected diagnostics only and reopen uncertain dependencies. When closure is due (Step 7), start [coverage challenge](references/adaptive-testing.md) before qualification inside that same review. Before freezing final candidate, compare actual behavior vs Goal/accepted changes; verify use cases, refusals, recovery, docs vs evidence; update/verify affected guidance and scenario history within authority; keep settled policy, flag gaps, revisit affected checks after changes. Focused tests → docs → clean commit → exact SHA/tree checks (refusals, retries, concurrency, recovery, terminal async, no duplicate effects). Log failed attempts in ledger.
7. **Land.** Multi-slice Goals: intermediate slices use plan review + candidate/CI gates; run **fresh independent challenge to closure** **once** on the integrated diff before the **final** slice lands (unless an earlier slice is hard to reverse). Visible changes: have that reviewer challenge whether users understand outcomes and act/recover; compare views w/ interaction, accessibility, side-effect evidence (screenshots alone aren't enough). Land via approved FF/PR/queue ([recovery](references/recovery.md)); push/open PR alone is unfinished.

## Close Once

1. **Pre-land closure challenge:** snapshot gaps + intended decision in ledger. Continue with the one fresh read-only coverage reviewer for the whole Goal (earlier slices + non-code commitments) per [closure reconstruction](references/contrarian-review.md#closure-reconstruction). Pass Goal + ordered owner turns (chat refs or sanitized excerpts); derive obligations before sharing assessment, spec reconciliation, accepted findings, exact diff, evidence. Keep original specs/docs accessible. Run before hard-to-reverse landings too; nothing left to land → review landed rev. Repairs return to that **same** reviewer (**unresumable, e.g. post-compaction: fresh reviewer w/ prior report + repair diff**). A merge changing reviewed diff is a repair. Post-"close": list minor findings or fix only no-second-look ones; **mandatory candidate checks still run even after a no-second-look minor fix.**
2. **Pre-land carryover:** if `main`/branch moved since testing, run `node "$SKILL_DIR/scripts/evidence-diff.mjs" --repo <path> --tested <sha> --json` (post-land: pre-land `--old-base`/`--new-base`, e.g. ledger Base + pre-merge `onto`; never post-land `origin/main`). Reuse closure review + proof on *(a)* `SAME_COMMIT`/`IDENTICAL_TREE` (`landed^{tree} == reviewed^{tree}`), or *(b)* `MAIN_MOVED_FEATURE_UNCHANGED` (`provesEquivalence: false`) only when reviewed diff is unchanged, policy permits, and [input reassessment](references/iteration.md#rebase-and-evidence) confirms all relevant inputs (deps, build, tests, settings, authority, data, env, runtime versions, deploy identity, timing, policy) are demonstrably equivalent (cite intervening commits + basis at close-out). `FEATURE_CHANGED`/`DIRTY_WORKTREE`/`UNKNOWN_REV`: rerun candidate verification and return repair diff to closure reviewer.
3. **CI / stand-in / missing gate:** verify terminal-green required CI on landed SHA. No hosted CI: run repo test/merge gate on landed commit and state **what it doesn't cover**. **No repo test gate either:** hold and ask owner — never treat ad-hoc checks as CI.
4. **Worktree cleanup:** inspect via `node "$SKILL_DIR/scripts/worktree-inventory.mjs"` if available; on Antigravity, record final `checkpoint` (`worktreeHeadSha`) first.
   - **Outer checkout:** after publication, CI/stand-in, and `merge --ff-only` of clean idle `main`, exit and run `git -C <starting-checkout> worktree remove <path>` (never `--force`).
   - **Inside worktree:** defer **only** if persistent cwd is trapped — report `"deferred (session cwd)"` + path + removal command. Never force-remove dirty/untracked worktrees.
5. **Close:** verify owner-facing commands/paths in owner's checkout (ff-only clean idle `main` first). Weave ledger facts into one answer (Finish Line, completion state, landed SHAs, CI/stand-in, scenario outcomes w/ rev/env/actor, closure review ID/verdict, cleanup, gaps, lessons, cost); note what challenge changed + proof (or confirmed unchanged) and limits. Complete host Goal per its rules; report unconfirmed host closure separately from verified delivery.

### Report the outcome

Lead w/ what changed, achieved vs goal, and why it matters (before/after, or safe storyboard sequence showing what changed for the user). Include doc changes/gaps, risks/owner decisions, key insight + evidence; use task-only facts, group proof (no repetition), honor any domain card once. Research: findings vs target, attribution limits, status/commitments (passed review can't upgrade study to verified). Omit inapplicable fields.

Separate observations/inferences/proposals and reported vs independently verified results. Tie checks to actor/env/rev; separate tested, reviewed, landed. Say “offline only” when true; keep counts, units, denominators, skips, failures. Never infer totals from passes, live behavior from offline, or omissions/obligations from missing evidence. Group required unknowns; link long logs.

Blocked: lead **genuinely blocked**, unblocker, next check (pair unblock + retry; later steps conditional) — replaces success heading; note local progress separately without a second completion label. Uncertain publication in opening only; say nothing submitted only if known; if unknown, name establishing check without assuming branch state or whether anyone checked.

Action only open obligations; keep authorization, conditions, exclusions, decision rights. Separate unrelated failures, preserve what was counted. Optional items: reasoned disposition (act, defer w/ trigger, drop), honoring domain ranking + benefit/risk/effort without widening scope; mark unknown risk/effort honestly. Never invent work or decisions.

## References

- [host-claude.md](references/host-claude.md) — Claude Code identity, cards, headless cap
- [host-antigravity.md](references/host-antigravity.md) — Antigravity CLI, hooks, state dir
- [contrarian-review.md](references/contrarian-review.md) — 2-part prompt & 12-area table
- [recovery.md](references/recovery.md) — parallel handoffs, successor Goals, `checkpoint.py`
- [iteration.md](references/iteration.md) — moved `main`/rebase, failures, shared resources, scenario history & investigations
