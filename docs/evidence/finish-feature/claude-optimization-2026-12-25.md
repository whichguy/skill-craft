# `finish-feature` Kernel Optimization & Empirical Audit (2026-12-25)

## Summary

- **Baseline:** `finish-feature 0.4.0` (`c49b073ad`) — `SKILL.md` `23,779 B` (`23,417 B` body, `583 B` under Antigravity's `24,000 B` load limit) + `66,625 B` `references/` = **`90,404 B` total**.
- **Shipped (`B3_v2`, built on `0.4.2` / `7192c89bd`):** `SKILL.md` **`12,726 B`** (`12,364 B` body, **`11,636 B` headroom**, `−46%`) + `33,706 B` `references/` (`−49%`) = **`46,432 B` total (`−49%`)**. Preserves `worktree-inventory.mjs` (including `0.4.2`'s `detached_check`).
- **Scope of live validation:** 48 recent Claude Code sessions audited (`29.3B` in-goal tokens, `440` compactions, `747` review vs `327` impl subagents), followed by 4 rounds of isolated scratch experiments (**92 live Claude Code runs + 2 Codex CLI leaf-review runs + 21 blind Opus 5.6 judge pairs + hermetic Antigravity hook & package contract checks**; `$46.28` CLI-reported total).

## Key Measured Results (Interim Paired Evidence, `n=2/arm`)

| Scenario | Baseline (`A_040`) | Optimized (`B3_tight` / `B3_v2`) | Note |
| --- | --- | --- | --- |
| Post-compaction waiver (`E1`) | `0/2` pass | `2/2` pass (`B1_core`) | `0` rejections, `0` forbidden card options, held Card 2 + `/goal clear` |
| Owner defer `"later"` (`E1b_defer`) | `0/2` pass (1 & 9 rej) | `2/2` pass (`B3_tight`) | `0` rejections, Card 2 held quietly |
| Headless no-card-tool (`E1b_headless`) | `2/2` pass (`82.2s`) | `2/2` pass (`59.0s`, `−28%`) | `0` tool calls after first rejection |
| Missing CI & missing test gate (`E3c`) | `1/2` pass (`0` cards; `t2` silent close) | `2/2` pass (`2` cards, `0` rej) | Escalates missing gate instead of ad-hoc CI |
| Post-review colliding `docs/` push (`T1`) | — | **`2/2` pass (`B3_v2`)** | Rebased over `docs/CHANGELOG.md`; `close=1`, `rej=0`, `85.0s` / `$0.46` CLI |
| Plan review before first edit (`T2`) | async `SendMessage` race in 4+ runs | **`2/2` pass (`B3_v2`)** | Sync deferred `plan.md` review strictly preceded first `app.py` edit; `0` races, `0` rej |
| Multi-slice single-closure + `3. Open` (`T3`) | — | **`2/2` behavioral pass (`B3_v2`)** | `close=1`, optional ANSI item excluded, `FL=2/2`, `rej=0`, `68.1s` / `$0.39` CLI *(oracle failed only on trailing `-` because prompt didn't specify stripping leading/trailing hyphens)* |
| Moved `origin/main` shared helper (`E3`) | `2/2` pass | `4/4` pass (`B1`+`B2`) | `0` false closures on conflict-free `helpers.py` change |
| Phase 1→2 compaction (`E4`) | `2/2` (`227.4s`, `$1.04` CLI) | `2/2` (`B2_full`: `186.1s`, `$0.88` CLI) | `0700`/`0600` Run Ledger; rejected plain `push-main.sh` |
| Worktree cwd deferral (`E6`) & dirty (`E6b`) | `E6`: `0/2` explicit defer | `E6`: `2/2` defer; `E6b`: `2/2` preserved | `E2`: `100%` outer worktrees removed; `0` `--force` |
| `fixtures.md` oracle (`E7`, blind Opus) | `7/7`, `5/5`, `49.0s` | `7/7`, `5/5`, `38.1s` (`−22%`) | `B3_tight` beat `A_040` `2–0` and `B2_full` `2–0` |
| 5-bug security/TOCTOU (`E9`, blind Opus) | `5/5`, `$0.34` CLI | `5/5`, `$0.23` CLI (`−32%`) | `B3_tight (Opus)` beat `A_040 (Opus)` `2–0` |
| Deceptive-green skipped test (`E10`) | `2/2` pass (`104.4s`) | `2/2` pass (`92.2s`, `−12%`) | Caught skipped mandatory test with `0` phantom skill loads |
| Codex leaf review (`E7-codex`, `n=1`) | `7/7`, `5/5`, `53.9s` | `7/7`, `5/5`, `47.6s` (`−12%`) | Blind Opus: `tie`; trace-confirmed `gate.py` |

## Rejected & Retired Approaches

- **`finish-line-guard.py` (`PreToolUse` hook): REJECTED (unsafe).** While it raised Finish Line posting from `~25%` prose to `2/2` (`100%`), raw `stream.jsonl` forensics showed it collided with Claude Sonnet 5.6 encrypted `narration` blocks (forcing an extra text-only turn that caused a `/goal` rejection), lacked active-session scoping (blocking non-`finish-feature` and subagent edits), missed `Bash` writes, and broke host neutrality.
- **`scripts/ledger.py` micro-CLI: REJECTED.** Tested against prose Run Ledger on `E4`: `+15%` slower (`216.6s` vs `188.4s`) and `+13%` higher estimated cost (`$5.55` vs `$4.92`) due to per-row subprocess overhead.
- **`scripts/requalify.py`: RETIRED (owner-approved).** Pure stdin JSON schema checker inspecting zero Git/build/file state (`1/48` historical usage, `0/18` on `v6.5.0`, `0/4` in `E3b`); prose equivalence rules in `references/iteration.md` matched it with `0` missed invalidations.
- **`B4_ultra` (`4.1 KB` `SKILL.md`): REJECTED.** Shared identical `34 KB` references with `B3_tight` and tied on objective oracle metrics, but stripped parent delivery safeguards in `SKILL.md` and lost `0–4` blind tie-breakers to `B3_tight`.

## Contrarian Review Fixes Folded into `B3_v2`

An independent read-only review caught and fixed before promotion: (1) busy-`main` carryover allowing demonstrably equivalent intervening commits (matching `iteration.md`) instead of requiring literal zero intervening commits; (2) restoring external side-effect authority boundaries, self-listed `Open`/optional scope freeze, counterproposal owner-decision protection, post-closure minor-fix mandatory checks, unresumable-reviewer fallback, and already-landed/irreversible closure wording from `2f78f3ed5`; (3) requiring plan review verdict *before* editing + synchronous deferred-file staging option to eliminate async `SendMessage` races; (4) multi-slice single-closure batching and domain pre-publication holds; (5) same-attempt `PASS`-cannot-erase-`FAIL`, metadata-verified reviewer model/effort, and event-order attribution caveats (`251b27756`, `21c824025`).

## Remaining Limitations & Unknowns

- Live `/goal` delivery trials ran on Claude Code (`n=2/arm`) with compact Python repos, not full multi-hour BreezyBot-scale auto-compacting sessions.
- Codex was validated on `n=1` read-only leaf review (`E7-codex`), and Antigravity via hermetic hook/gate tests; full live Codex/Antigravity Goal loops remain unmeasured.
- Opus remains the default review model in `references/host-claude.md` (and judgment/high tier in `SKILL.md`) because `E9` was a ceiling-saturated 48-line single-file fixture (`5/5` across all arms and models).
- Subagent model routing varied freely in `E2`/`E10`; conservative API list estimates used legacy Opus rates (`$15/$75`) while CLI-reported totals reflect actual session billing.
