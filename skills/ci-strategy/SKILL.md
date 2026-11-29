---
name: ci-strategy
description: >-
  Use when designing, auditing, or refactoring a repository's CI strategy and
  test-tier pipeline (for ShipLoop test-strategy/release-plan or standalone
  repos): stop overtesting trivial edits while eliminating undertesting and
  escaped regressions on major/hub changes, balance shards without CPU thrashing,
  and gate releases on verified full runs.
version: 0.1.0
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: prompt-only
---

# ci-strategy — Risk-Proportional CI Orchestration

Design and audit continuous integration pipelines so checks are **proportional to change risk**, **anchored on measured timings**, and **honest about coverage boundaries**. Avoid both extremes: paying multi-minute test taxes on trivial documentation edits, and running misleading "partial" subsets on high-fanout changes that let real regressions reach release tags.

**Not for:** authoring individual unit or integration test cases (covered inside ShipLoop or your repository's test suites) or auditing local test-run side effects and workspace cleanliness (use `test-harness`). This skill owns **pipeline tiers, selection rules, shard topology, time budgets, and release gates**.

## Modes

| Mode | When | Outcome |
|---|---|---|
| **Design** | Greenfield CI setup, or ShipLoop `test-strategy` / `plan` / `release-plan` | A 4-tier CI policy, explicit time budgets, shard plan, release-gating contract, and automated tier-invariant checks |
| **Audit & Rationalize** | Existing CI feels slow on small edits, misses regressions on major edits, or flakes/thrashes | Empirical Pareto + over/undertesting evidence table, targeted fixes, and before/after wall & CPU measurements |

## Four-Tier Contract

Every repository defines four explicit tiers (plus optional opt-in live/deployed checks kept separate from hermetic CI):

| Tier | Trigger (Change Class) | Wall Budget | What Runs | Hard Invariant |
|---|---|---:|---|---|
| **Tier 0: Trivial / Preflight** | Docs/prose/non-runtime edits; also runs first on every push | `< 30s` | Lint, syntax, manifest/schema, and release-boundary checks | **Zero code suites** run for docs-only changes; preflight **gates** downstream shards (fail-fast) |
| **Tier 1: Fast Baseline (`smoke`)** | Every ordinary code change | `< 2m` | Fast invariant/contract suites (`<= 30s` each) + changed test files | **No suite `> 30s` belongs in `smoke`** |
| **Tier 2: Scoped Impact** | Bounded leaf changes (`fanout <= limit` and `est_cost < 50%` of Tier 3) | `2–6m` | Tier 1 + **every** direct consumer of changed files | **Never substitute a partial subset for a hub** |
| **Tier 3: Full Qualification & Release Gate** | Any hub/shared-core change, CI/build/dependency change, release/tag, or scheduled drift canary | `< 15m` (sharded) | Complete hermetic inventory + package/install verification | **Publish/tag releases only after Tier 3 passes** on the exact candidate SHA |

See `references/tier-model.md` for escalation thresholds, hub classification, and Tier 4 (live/deployed) separation.

## Five-Step Audit & Design Workflow

1. **Inventory & Duration Pareto (`references/audit-playbook.md#1-inventory-and-duration-pareto`):**
   - Measure actual per-suite durations from CI receipts or runner logs (never guesses).
   - Bucket suites (`<=5s`, `5–30s`, `30–120s`, `120–300s`, `>300s`). Flag any `>30s` suite sitting in Tier 1 (`smoke`) and any single-process mega-suite dictating the full-CI wall floor.
2. **Overtesting Probe (`references/audit-playbook.md#2-overtesting-probe`):**
   - Simulate a docs-only edit, a comment/metadata edit, and an isolated leaf edit. Verify trivial edits terminate at Tier 0 (`<30s`) and leaf edits do not pull unrelated subsystems.
3. **Undertesting / Escape Probe (`references/audit-playbook.md#3-undertesting-and-escape-probe`):**
   - Inspect the last 10–20 red CI runs and the repository's highest-fanout ("hub") files. Verify Tier 1/2 catches leaf regressions and hub edits escalate to Tier 3 instead of running a partial proxy subset (`references/anti-patterns.md`).
4. **Runner Topology, Sharding & Contention Check (`references/audit-playbook.md#4-topology-sharding-and-contention`):**
   - Collapse sub-minute micro-jobs into an existing shard; remove empty aggregator jobs unless branch protection requires one check name; run fast preflight checks before heavy matrices; set explicit artifact `retention-days`.
   - Rebalance shards from fresh receipts, and measure **both wall clock and total suite CPU-seconds** after any concurrency/dispatch change so CPU thrashing is caught immediately.
5. **Decision Record & Drift Guards:**
   - Record the tier rules, budgets, escalation triggers, and release gate in project knowledge (`KNOWLEDGE/architecture.md` `AD-<n>` and `KNOWLEDGE/environment.md` inside ShipLoop, or `docs/ci-strategy.md` standalone).
   - Add deterministic contract tests pinning tier invariants (for example: `max(smoke) <= 30s`, docs-only changes select Tier 0, hub files escalate to Tier 3, preflight gates downstream jobs).

## References

- `references/tier-model.md` — Tier 0–3 definitions, hub escalation rule, release-gating patterns, and Tier 4 boundary
- `references/audit-playbook.md` — Concrete recipes for duration Pareto, trivial/escape probes, shard simulation, and contention measurement
- `references/anti-patterns.md` — Real CI failure modes (mega-suites in smoke, hub substitution, post-release CI, micro-VMs, LPT thrashing, duplicate failure annotations)
