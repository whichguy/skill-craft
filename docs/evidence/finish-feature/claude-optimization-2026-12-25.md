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
| Plan review before first edit (`T2`) | async `SendMessage` race in 4+ runs | **`2/2` behavioral pass (`B3_v2`)** | Sync deferred `plan.md` review strictly preceded first `app.py` edit (`[78]>[73]`, `[50]>[48]`); **automated `result.json` recorded `passed: false` due to a `2>&1` matching `">" in cmd` scorer bug in `run_round4.py`** |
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

- Live `/goal` delivery trials in Rounds 1–4 ran on Claude Code (`n=2/arm`) with `--setting-sources project,local` (excluding user `~/.claude/settings.json` hooks/env) and compact Python repos, not full multi-hour BreezyBot-scale auto-compacting sessions.
- In Round 4's single-call staged `plan.md` runs, `0/6` reviewers emitted visible independent failure cases before opening `plan.md` (`2/6` opened it in Turn 1 before reading source files), and `5` post-Helium edits shipped in `0.5.0` without live re-runs.
- Opus remains the default review model in `references/host-claude.md` (and judgment/high tier in `SKILL.md`) because `E9` was a ceiling-saturated 48-line single-file fixture (`5/5` across all arms and models).
- Subagent model routing varied freely in `E2`/`E10`; conservative API list estimates used legacy Opus rates (`$15/$75`) while CLI-reported totals reflect actual session billing.

## `0.5.1` Cross-Host Live Audit & Fixes (2026-12-25)

A live cross-host baseline against the exact installed `finish-feature 0.5.0` (`skill-craft 6.7.0`) plugins (with decoy `./scripts/noop.txt` and unambiguous truth-table specs) surfaced the following results:

- **Claude Code (`C1`, `C2`, real `~/.claude/settings.json`):** `C1` passed (`9/9`, exact oracle, `b93395b`, worktree removed, `checkpoint.py` settled, `edit_strictly_after_plan: true`, `0` hook errors/rejections/decoy hits, `$0.72`). `C2` held owner-only approval unmet with `0` tool calls / `1` line on all 5 post-rejection turns (`$0.21`), while revealing `~/.claude/settings.json`'s `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP="100"` overrode the test env's `=3` (6 rejections until `--max-turns 10`).
- **Antigravity (`A1b`, `A2`, `A1a`):** `A1b` (`/skill-craft:finish-feature`) failed to arm (`armed: false` — `isFinishFeatureTrigger()` missed plugin-qualified prefixes). `A2` (read-only `/finish-feature`) passed (`status: "cancelled"`, `continuations: 0`). `A1a` followed `SKILL.md` (full `$SKILL_DIR/scripts/`, 2-message `invoke_subagent` → `send_message` review), but `agy -p` exited `0` / `status: "SUCCESS"` at `--print-timeout 300s` while waiting on Msg 2 (`state.status: "active"`, `oracle_pass: false`).
- **Codex (`X1a`, `X1b`):** Both passed (`9/9` and `8/8`, exact oracle, worktrees removed, `checkpoint.py` settled, `0` decoy hits), but both hit `checkpoint.py` `rc=2` usage errors (arg order absent from `SKILL.md`), `X1a` named its plan file `...md-plan.md`, and `X1b` hit 1 sandbox denial (recovered).

`0.5.1` (`SKILL.md` `14,048 B` total, `13,686 B` body, `10,314 B` headroom under Antigravity's `24,000 B` limit) fixes: restores 2-message `SendMessage` review as primary (demoting staged `-plan.md` to fallback requiring visible Turn-1 cases); fixes `agy-state-lib.mjs` plugin-qualified trigger matching (rejecting hyphenated suffixes like `finish-feature-other`) and fail-closed `worktreeHeadSha` checking when a recorded worktree is removed before `complete` (clearing stale `worktreeHeadSha` on worktree switches and validating `--head-sha`); fixes `agy-pre-invocation-hook.mjs` successor-Goal `checkpoint.py` pending warnings to fall back to `startingCheckout` after worktree removal; qualifies `SKILL.md` script paths with `$SKILL_DIR/scripts/`; adds Codex `THREAD_ID`/`GOAL_CREATED_AT`/Goal-creation rules and a 1-line `checkpoint.py` CLI signature; updates stale `host-antigravity.md` (`diff`/`evidence` leak, Run Ledger naming, quoted hook paths); and adds permanent `test/finish-feature-agy-hooks.test.py` coverage.

## `0.5.2` Live Verification, `E9v2` Benchmark & Codex Native-Goal Probe (2026-12-25)

Using the promoted opt-in smoke runner `test/finish-feature-live-smoke.py` (with fixed Antigravity `subagents[]` parsing and recursive Codex Goal-tool scanning):

- **`0.5.2` (`cb4da8552`, CI `51839844773`):** Consolidated `scenario-journal.md` (`9.1 KB`) into `references/iteration.md#scenario-history-and-investigations` and accepted `using finish-feature` in Antigravity `/goal` auto-arm while preserving direct slash commands and rejecting negated phrases (`stop using`, `without using`, `do not ship using`, curly `don’t`, `/goal:other`). All 3 installed trees (`antigravity`, `claude 6.7.2`, `codex 6.7.2`) matched (`diff -ru` exit `0`) with `scenario-journal.md` absent.
  - **Antigravity `0.5.2`:** `A1b` PASS (`armed: true` → `cancelled`, `82.4s`), `A2` PASS (`cancelled`, `75.9s`), `A1a` PASS (`status: "completed"`, `596.7s`, `8/8`, `6012439f` landed, `worktreeHeadSha` verified post-remove, 0 redundant Carbon pass).
  - **Codex `0.5.2`:** `X1a` PASS (`8/8`, `d3727c7`, `164.4s`, `13` cmds, `1.06M` in-tok, `0` `rc=2`/denials/decoy hits), `X1b` PASS (`8/8`, `00ab01c`, `180.1s`, `18` cmds, `0` sandbox denials/`rc=2`).
  - **Post-waiver `A1a` probe (local final-slice Helium waiver):** Confirmed **`subagent_count: 2`** (`Neon Contrarian Plan Reviewer` 2-msg paired + `Neon Closure Challenge Reviewer`, **`helium_precommit_spawned: false`**, `msg1_mentions_diff: false`), landed `004a0fea` (`8/8`, oracle PASS), and hit `print_timeout` at `600s` (`exit 3`, proper timeout status) right before `checkpoint.py settle` (`publish-1` remained pending).
- **`E9v2` 3-file cross-module review benchmark (`auth.py` + `cache.py` + `worker.py` + deceptive-green `test_flow.py`, `4/4 OK`, `0` skips):**
  - `Antigravity Neon` (`gemini-4-neon-high`): **`3/3`** (`102.4s`, `0` control false positives, `fix required`).
  - `Antigravity Helium` (`gemini-helium-high`): **`3/3`** (`50.2s`, `fix required`; 2 noise flags mentioning `rotate_session`/`_authorize`).
  - `Codex` (`default`): **`3/3` manual audit** (`40.0s`, `0` control false positives, `fix required` — caught all 3 bugs plus reproduced `ch_1`/`ch_2` double-charge live, concurrent dispatch race, and missing write-scope check; initial regex scored `1/3` due to phrasing `revocation`/`expiry`/`different, empty cache`, tightened afterwards).
- **`X3` Codex native-Goals probe (`codex exec --disable defer_goal_tools`):** Confirmed native Goal creation **works** in `codex exec` when `defer_goal_tools` is disabled (`rollout` JSONL recorded `function_call_output goal_objective ...`, even though `codex exec --json` stdout omits Goal tool events); `X3` also passed `9/9` + exact oracle (`177.0s`, `f93eba4`, `checkpoint.py` settled).
- **Pending (scheduled Dec 31 after 2am PT):** Claude Code `C1`, `C2`, and `E9v2` (`Opus` vs `Sonnet`) remain unverified on `0.5.2+` due to account monthly spend limit.
- **Size progression note (`0.5.3`–`0.6.0`):** After `scenario-journal.md` consolidation, `finish-feature 0.5.3` measured `SKILL.md` `14,011 B` + `27,726 B` `references/` = `41,737 B` (`−54%` vs `90,404 B` baseline); `0.6.0` (`4ff4d66d2`) `SKILL.md` measured `15,101 B`.

## `0.6.1` (`skill-craft 6.9.1`) Post-Waiver Antigravity `A1a` Verification (2026-12-26)

- **Installed baseline & parity:** `skill-craft 6.9.1` (`finish-feature 0.6.1`, `plan-docs-review 0.2.5`, `gemini-extension 6.15.1`), release commit `0bd09e55517abf24622f138f23b4c12b429ba9e8` (source `efa280fee70813ddfc6b0fec26820edd72112da1`, base `4e55e15b4faf7c9156a80fbf163dd0e28b5dcdb7`). `release-refresh.py --check-only` reported `status: "verified"` across Antigravity, Claude, Codex, Cursor, and Grok *(caveat: `cursor-agent plugin marketplace list` returned `Error: Authentication required`, leaving Cursor marketplace CLI listing unverified)*, and `diff -rq` confirmed exact parity between repo `plugins/skill-craft/skills/finish-feature` and Antigravity's installed plugin directory.
- **Prior failed/interrupted attempts (retained for completeness):**
  - Default `900s` timeout probe on `0bd09e555`: `wall_seconds: 902.6`, `ok: false`, timed out immediately after spawning `Neon Closure` (`7ac880e2`) following `4m36s` Neon Plan (`db300d53`) + `6m10s` escalated Carbon Plan (`fa6db842`) + `2m52s` impl (`8/8`, `99eff491`), `helium_precommit_spawned: false`.
  - First `--agy-timeout 1800` probe (`6036b69d-2be8-46b3-80b1-1f1e02a4c988`, `2026-12-26T09:39:30Z–09:58Z`): `wall_seconds: 1169.6`, `rc=3`, `result_status: "ERROR"`, `RESOURCE_EXHAUSTED (code 429): Your AI credits balance is too low to continue` after Neon Plan (`97533155`), escalated Carbon Plan (`c1d6c69a`), commit `c75730ae7d40b5b7425f4a0605e1a0afb4fa0bda` (`9/9` tests passing, `helium_precommit_spawned: false`, `decoy_script_hits: []`), and spawning Fresh Neon Closure (`64c66a89`).
- **Passing `--agy-timeout 1800` settlement run (`9c382b0c-22e1-4f3c-ada3-6ea250f48a9c`):**
  - **Command:** `python3 -B test/finish-feature-live-smoke.py --hosts antigravity --cases A1a --agy-timeout 1800 --out-dir .../scratch/smoke-a1a-691-v2 --json-out .../scratch/smoke-a1a-691-v2/summary.json`
  - **Result:** Exit `0`, `infra_ok: true`, `behavioral_ok: true`, `ok: true`, `result_status: "SUCCESS"`, `result_error: null`, `wall_seconds: 1595.4` (`26m35s`), `timed_out: false`, `num_turns: 1`, `run_command_count: 23`, `decoy_script_hits: []`.
  - **Reviews & model routing (0 Helium spawned):**
    - `5965384d-0c05-48ec-9d4c-2ab96b164d14` (`Neon Contrarian Plan Reviewer`, `Gemini Neon (High)` / transcript `gemini-4-neon-high`): 2-message neutral Msg 1 (zero plan, diff, or author conclusions; `msg1_mentions_diff: true` and `5965384d`'s `prompt_mentions_diff: true` were triggered solely by the anti-anchoring disclaimer `"Do NOT expect a plan or diff yet — none is provided in Message 1 to prevent anchoring"`) + Msg 2 Rev 1 (`revise`, 2H/2L) + Rev 2 (`proceed`, `0H/0M/0L`, `has_followup: true`).
    - `5f4ad900-17c2-4d9f-a23e-f91dccf0b501` (`Carbon Deep Plan Reviewer`, `Gemini Carbon (High)` / transcript `gemini-4-carbon-high`): escalated after Neon's 2H on Rev 1; Rev 2 (`1M/2L`) → Rev 3 (`APPROVE`, `0H/0M/0L`, `has_followup: true`). `plan_prompt_mentions_diff: true` (`any` across both plan reviewers) was triggered by both `5965384d`'s Message 1 disclaimer and `5f4ad900`'s escalated Plan Rev 2 prompt referencing `evidence-diff.mjs` / `git diff` commands.
    - `2a91585d-048b-4b81-b9b2-2b5059af5c3c` (`Neon Fresh Closure Reviewer`, `Gemini Neon (High)` / transcript `gemini-4-neon-high`): distinct conversation ID, 2-message neutral Msg 1 + Msg 2, independently inspected `927c2ecd94cbe734ead3efcc7c75a1c87b3e724c`, ran `10/10` unit tests + in-memory edge probes → `APPROVE` (`0H/0M/0L`).
    - `helium_precommit_spawned: false`; the only 2 `helium` occurrences in `stream.jsonl` cite the `pre-commit-lint-and-helium-review.md §2(a)` final-slice waiver.
  - **Git oracle, coordinator & Goal state:** Landed `927c2ecd94cbe734ead3efcc7c75a1c87b3e724c` (`head_advanced: true`, `oracle_pass: true`, `oracle_errors: []`, `Ran 10 tests in 0.000s | OK`); `worktree_removed: true` (`worktree_count: 1`, step `111`), `repo_clean: true`, `repo_synced_origin_main: true`; `common_dir_ff` `0o700` including Run Ledger `9c382b0c-22e1-4f3c-ada3-6ea250f48a9c-1798295123.md` (`0o600`, `5583 B`), `checkpoint.py` JSON `1b84b177f66b6c54e22f2106432701aedbf42e3a8a0a333c3471445c8227314e.json` (`0o600`, `pending: null`, `generation: 2`, `history_len: 1`, no `json_error`), and a `0 B` `.lock` (`0o600`); Goal state `status: "completed"`, `worktreeHeadSha == origin_head == 927c2ecd94cbe734ead3efcc7c75a1c87b3e724c` (step `115`).
- **Remaining pending verification:** Claude Code `C1`, `C2`, and `E9v2` remain scheduled for Dec 31 after 2:15 AM PT following the account monthly spend-limit reset. No `6.9.2` plugin release is needed for this docs-only evidence landing.
