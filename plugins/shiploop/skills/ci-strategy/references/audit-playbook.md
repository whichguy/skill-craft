# CI Audit & Tuning Playbook

Always ground CI changes in **measured receipts and git history**, never guesswork. Run each probe below in an isolated check or read-only simulation before changing workflow files.

## 1. Inventory and Duration Pareto

1. Collect per-suite durations from recent green CI receipts (or JUnit/TAP test reports) running at the target worker concurrency (`--jobs N`).
2. Bucket suites into five tiers:
   - `<= 5s` (instant)
   - `5–30s` (fast — eligible for Tier 1 `smoke`)
   - `30–120s` (medium)
   - `120–300s` (heavy)
   - `> 300s` (mega — potential wall-clock bottleneck)
3. Flag two immediate defects:
   - Any suite `> 30s` inside Tier 1 (`smoke`).
   - Any single mega-suite whose duration exceeds the Tier 3 wall budget (since no amount of cross-VM sharding can make full CI faster than its slowest single-process suite until that suite is split or parallelized internally).

## 2. Overtesting Probe

Simulate at least three trivial changes against the repository's CI selector:
1. Pure documentation edit (`README.md`, `docs/*.md` not read by tests).
2. Comment or non-runtime metadata edit.
3. Single leaf module edit in an unrelated component.

**Pass criteria:**
- (1) triggers **Tier 0 only** (`< 30s`, `0` code suites).
- (3) stays under the Tier 1/2 budget (`< 2m` for leaf smoke, `< 6m` if scoped consumers exist) and does not pull unrelated subsystems.

## 3. Undertesting and Escape Probe

1. Inspect the last **10–20 red CI runs** on the default branch (for example via CI run history / logs). Classify each failure:
   - Real regression caught before merge/release?
   - Real regression that *escaped* a fast/partial PR check and only blew up after merge/release?
   - Flaky test / timeout / infra error?
2. Identify the repository's **top 10 highest-fanout ("hub") files** (files imported or referenced by `> threshold` suites).
3. Simulate editing each hub file: verify the selector either includes **100% of direct consumers** or escalates directly to **Tier 3 (full)**. Flag any rule that drops consumers or substitutes a smaller proxy list.
4. Check release order: confirm whether tags, package artifacts, or deployments are published *after* Tier 3 passes or *before*.

## 4. Topology, Sharding, and Contention Verification

1. **VM & job audit:** Count total VMs spawned per run. Merge sub-minute micro-jobs (`< 60s` total work) into a peer job; run preflight/boundary checks inside the planning/gate job before fanning out matrices; remove empty aggregator jobs when branch protection does not require a single check name.
2. **Artifact & log hygiene:** Check `retention-days` on uploaded artifacts (avoid unbounded 90-day accumulation), ensure summary steps do not emit duplicate red annotations on already-failed jobs (while still failing on missing/corrupt receipts), and keep stdout logs human-readable.
3. **Shard balancing:** Partition suites across shards using fresh green receipt durations (LPT across VMs). Keep shard count minimal while respecting runner concurrency quotas.
4. **Empirical contention check (critical):** Whenever changing worker concurrency (`--jobs N`) or dispatch ordering (such as FIFO vs longest-first inside a shard), measure **both**:
   - **Wall-clock duration** per shard, **and**
   - **Total suite CPU-seconds** (`sum(duration_seconds)` across all completed suites).
   If total suite CPU-seconds jump materially (for example `+20%` or more) or timing-sensitive tests fail, the dispatch change is causing CPU/I/O thrashing by stacking heavy subprocess suites concurrently on the same runner. Revert the thrashing schedule or split the heavy suites across separate VMs instead.

## 5. Drift Guards

After fixing or designing the CI setup, encode its invariants as fast automated tests:
- `max(duration(s) for s in smoke) <= 30s`
- Docs-only paths resolve to Tier 0 (except fixture/test-read paths)
- Hub paths resolve to Tier 3 (`full`)
- Preflight/boundary runs before downstream test matrices
- Every cataloged suite runs exactly once across Tier 3 shards (`Counter == 1`)
