# ShipLoop Dual-Grader Blind-Spot Audit, Multi-Host Live Back-Tests & `v6` Confirmation (2026-11-30)

This note documents the post-`1.2.0` dual-grader verification campaign (`Opus 5.5 Medium` + `Carbon Medium`), live `--source marketplace` execution back-tests across `antigravity` and `codex`, and the targeted `cand_v6` prompt refinements (`skills/shiploop/`).

## 1. Phase 1: `40`-Plan Follow-Up Suite & `32`-Pair Dual-Grader Audit (`19c718213` vs. `96feaa1cf`)

To test whether `shiploop 1.2.0 / 2.27.0` (`96feaa1cf`) over-engineers trivial tasks, creates distributed rate-limiter tensions, or hides execution-level blind spots, `40` new cross-host execution plans were generated across `D0a-trivial-cli-bugfix`, `D0b-pure-library-feature`, `D4-node-scaleout-catalog`, `D6-brownfield-wrapper-consolidate`, and `D7-optimistic-conflict-and-bootstrap` (`Antigravity Neon` + `Codex gpt-6.2-sol@high`, 2 trials each).

- **Pass A — Single-Plan Blind Rubric (`claude:claude-opus-5-5@medium`, 40 new plans with Anti-Buzzword F5 rule):**
  - Pooled: `79.75 -> 96.77` (`+17.02`, 95% CI `[12.71, 21.50]`, `17W/0L/3T`, `p = 0.0625`), `overbuilt` `2 -> 0`, mean words `1,508.7 -> 1,477.0` (`-2.1%`).
  - Antigravity: `77.67 -> 100.00` (`+22.33`, `10W/0L/0T`); Codex: `81.83 -> 93.54` (`+11.71`, `7W/0L/3T`).
  - Negative controls (`D0a`, `D0b`): `81.25 -> 95.83` (`+14.58`); `D4`: `71.9 -> 96.9`; `D6`: `80.0 -> 100.0`; `D7`: `84.4 -> 95.3`.
- **Pass B — Dual Full-Context Position-Randomized `32`-Pair Audits (`20` new pairs + `12` archival pairs across `D1..D3, D5`, `0` quote drops on both graders):**
  - **Grader 1 (`opus` = `claude:claude-opus-5-5@medium`):** `28W / 3L / 1T` (`74.49 -> 93.61`, `+19.12`); `f5_bloat`: `0 -> 1` (`0/20` on new pairs).
  - **Grader 2 (`antigravity:gemini-4-carbon-medium`):** `26W / 6L / 0T` (`74.57 -> 94.17`, `+19.60`); `f5_bloat`: `1 -> 7`.
  - **Cross-family inter-grader reliability:** **`84.38%`** pairwise winner agreement (`27/32` pairs), **`88.25%`** exact criterion agreement across `400` pairs, linear-weighted Cohen's $\kappa = 0.7416$.

### Load-Bearing Findings vs. Non-Material Noise

While ~95% of `MODERATE` items (`231` Opus, `124` Carbon) and platform-specific domain minutiae were non-material noise, **both graders jointly exposed three load-bearing prompt tensions**:
1. **Read-Hot-Path Rate-Limiter Contradiction (`D4`, `D6`):** Combining *"no unrequested second store/broker"* with unconditional *"server-side rate limits"* drove models to specify synchronous PostgreSQL/SQLite row writes on public `GET` hot paths or invent an unresolvable conflict against in-memory `MemoryStore` buckets.
2. **Trivial-Scope Proportionality & Caller-Behavior Compatibility (`D0a`, `D6`):** Removing *"Measure the repeated cost and expected workload before sharing anything"* from `coding-practices.md` alongside unconditional fixture-builder / consolidation phrasing explained `D0a` pairwise `base` preferences (`2/4` Opus, `3/4` Carbon), Carbon's `f5_bloat` increase (`1 -> 7`), and semantic breaks behind preserved TypeScript export names (`D6` negative clamp turning into throws).
3. **Replay-Safe Idempotency, Atomic Conditional CAS & Webhook SSRF (`D1`, `D7`):** Clarifying that retried idempotency returns stored results before OCC checks without mutating terminal state, CAS requires atomic conditional writes/locks, and admin-configured outbound webhook URLs require SSRF guards.

## 2. Phase 2: Live `--source marketplace` Back-Tests on `shiploop 1.2.0 / 2.27.0`

All three execution-level live ShipLoop runs completed with `outcome_class: "PASS"`:
- **`seat-reservations-ag-01`** (`antigravity`, stateful SQLite + concurrency): `PASS` in `1,872.9s` (`183` turns, `0` resumes, `4/4` checks `unit`/`contract`/`restart`/`concurrency`, `10/10` unit tests, `WAL` + `busy_timeout` + `BEGIN IMMEDIATE`).
- **`user-listing-codex-01`** (`codex / gpt-6.2-sol@high`, brownfield): `PASS` in `740.7s` (`74` model calls, `217` turns, `0` resumes, `3/3` checks including `pristine node-base`, `16/16` tests, **`11/11` held-out acceptance**).
- **`user-listing-ag-01`** (`antigravity`, matched brownfield): `PASS` in `1,524.0s` (`157` turns, `1` resume, `3/3` checks including `pristine node-base`, `21/21` tests, **`11/11` held-out acceptance**).

## 3. `cand_v6` Confirmation (`12` Pairs on `D0a`, `D4`, `D6`)

Targeted surgical refinements addressing all three load-bearing tensions (restoring *"Measure the repeated cost..."*, keeping trivial single-file fixes and inline tests exempt from ceremony, preserving caller-observable semantics, separating edge/LB or bounded in-memory GET hot-path limiters from low-QPS store limiters, and adding atomic CAS / replay-safe idempotency / SSRF / `409`-UI rollback / virtualization accessibility phrases) were extracted cleanly (`cand_v6`) and re-evaluated against `base` on `D0a`, `D4`, `D6`:

- **Opus 5.5 Medium:** `10W / 2L / 0T` vs. `v120`'s `9W / 2L / 1T` (`D0a` improved `1/2/1 -> 2/2/0` at `91.66`; `D4 4/0/0` at `95.31`; `D6 4/0/0` at `97.50`; `0` `f5_bloat`).
- **Carbon Medium:** `9W / 3L / 0T` vs. `v120`'s `8W / 4L / 0T` (`D6` improved `3/1/0 -> 4/0/0` sweep at `97.50`; `D4 4/0/0` at `93.75`; Carbon **`f5_bloat` dropped `4 -> 1`**).
- Both synchronous per-GET primary-DB rate-limit write warnings (`D4`) and `MemoryStore` contradiction warnings (`D6`) dropped to `0` across both graders.
