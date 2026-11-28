# CI Strategy Anti-Patterns

Concrete failure modes observed in real repositories and how to replace them.

| Anti-Pattern | Symptom | Why It Fails | Fix |
|---|---|---|---|
| **Mega-suite in `smoke`** | Trivial 1-line edits wait 5–10+ minutes | A single slow integration/contract suite (`> 30s`) inside the fixed baseline taxes every push | Enforce a strict `<= 30s` per-suite ceiling on Tier 1 (`smoke`); move slow suites to Tier 2/3 |
| **Fake partial on hubs** | Fast tier takes 14–20m yet still misses regressions that break `main` | Swapping a hub's 30–60 real consumers for a smaller fixed proxy list silently drops coverage while costing nearly as much as full CI | Escalate high-fanout hub edits straight to **Tier 3 (full)** — pay once for 100% certainty |
| **Post-release CI** | Releases publish tags/packages even when `main` CI is red | Publishing before Tier 3 finishes turns CI into a slow post-mortem | Gate release/asset publication on green Tier 3 on the exact candidate SHA |
| **Docs triggering full code smoke** | Editing `README.md` or prose runs code suites for minutes | File-change router has no Tier 0 prose-only bypass | Add Tier 0 short-circuit when only unreferenced docs/metadata changed |
| **Micro-VMs & phantom aggregators** | 5s of tests take 25–40s on a dedicated VM; extra VM just checks `needs:` | Full VM boot + checkout + runtime setup overhead per tiny job | Fold sub-minute jobs into an existing shard; drop empty aggregator jobs unless branch protection requires a single check name |
| **Matrix before preflight** | Broken lint/manifest/boundary wastes 60+ job-minutes before failing | Preflight runs in parallel with the matrix instead of gating it | Run preflight/boundary checks inside `plan` before the test matrix starts |
| **Blind longest-first intra-VM dispatch** | Total suite CPU time spikes (`+25–30%`) and load-sensitive tests fail | Running the 4 heaviest subprocess-spawning suites at `t=0` saturates a 4-vCPU runner | Balance **across** VMs with LPT using fresh receipts; keep intra-VM dispatch un-thrashed (FIFO or controlled concurrency) and always compare total suite-seconds before/after |
| **Stale duration catalogs** | One shard takes 2× longer than peers (`27m` vs `12m`) | Suites grow over time while shard assignment uses months-old timings | Refresh durations from green Tier 3 receipts whenever shards drift `> 25%` |
| **Duplicate summary failures & missing retention** | Every failed shard shows two red steps; thousands of old artifacts pile up | Summary step exits 1 on valid failed-job receipts and omits `retention-days` | Exit 0 when a valid receipt faithfully records a failed job (still exit 1 on missing/forged receipts); set explicit `retention-days` |
