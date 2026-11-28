# CI Tier Model & Release Gating

A rational CI strategy matches verification cost to **blast radius** and **reversibility**, without inventing misleading middle tiers that cost nearly as much as full qualification while still letting regressions escape.

## Tier Definitions

### Tier 0 — Trivial & Preflight (`< 30s`)
- **Scope:** Fast static checks (lint, syntax, schema/manifest validation, boundary checks) that run on **every** push/PR before any test matrix starts.
- **Short-circuit trigger:** Changes touching only non-executable prose (`*.md` outside executable/fixture directories), comments, or non-runtime repository metadata (for example `LICENSE`, `.gitignore`) terminate at Tier 0 with **zero test shards** spawned.
- **Gate invariant:** A failing preflight check **blocks** downstream test shards so broken formatting, invalid manifests, or boundary violations fail in `< 30s` rather than burning full matrix minutes.
- **Fixture guard:** Never classify a markdown file or fixture directory as trivial if any test suite reads or pins it.

### Tier 1 — Fast Baseline (`smoke`, `< 2m` total wall)
- **Scope:** Small, high-signal invariant and contract suites that run on every ordinary code change.
- **Hard ceiling:** **Every suite in `smoke` must complete in `<= 30s`** under normal parallel load. A single 3–5 minute suite inside `smoke` forces every trivial code change to pay a multi-minute tax.
- **Content:** Schema/frontmatter checks, CLI routing contracts, policy guards, and fast core invariants.

### Tier 2 — Scoped Impact (`2–6m` total wall)
- **Scope:** Tier 1 (`smoke`) **plus** every suite directly covering or importing the changed files, **plus** changed test files themselves.
- **Eligibility condition:** Only use Tier 2 when **both** hold:
  1. **Complete direct coverage:** The blast radius is bounded (`fanout <= threshold`, typically `<= 8` suites) so **zero direct consumers are dropped**.
  2. **Material speedup:** Estimated Tier 2 wall time is strictly `< 50%` of Tier 3 (full CI). If scoped selection already approaches half or more of full CI wall time, running a partial subset is poor economics — escalate to Tier 3.

### Tier 3 — Full Qualification & Release Gate (`< 15m` sharded)
- **Mandatory escalation triggers:**
  - **High-fanout / hub files:** Shared prompts, core libraries, protocol/dispatcher entrypoints, or fixtures read across many suites (`fanout > threshold`). **No fake partial:** never swap a hub's real consumers for a smaller proxy list in routine CI.
  - **CI / build / dependency infrastructure:** Changes to CI workflow definitions, test runners, duration catalogs, lockfiles, or packaging scripts.
  - **Release / tag / promotion commits:** Every release candidate, version bump, or package publication.
  - **Scheduled drift canary:** Weekly/periodic full run on floating runtime channels (such as latest stable Python/Node or runner OS updates) so upstream image drift is detected even with zero commits.
- **Release-gating invariant:** Package publication (creating tags/releases, uploading marketplace zips, deploying production artifacts) **must wait until Tier 3 passes** on the exact candidate commit SHA. Running Tier 3 *after* publishing turns CI into a post-mortem.

### Tier 4 — Live / Deployed Verification (Explicitly Separate)
- Checks requiring live external credentials, hosted sandboxes, real browser sessions against deployed URLs, or paid/rate-limited APIs belong in explicit opt-in or post-deploy environment gates — never silently mixed into hermetic CI or faked as Tier 3 coverage.

## Recording Decisions

- **Inside ShipLoop runs:** Record the chosen tier triggers, budgets, shard topology, and release gate as `AD-<n>` in `KNOWLEDGE/architecture.md`, and record the exact runnable `focused` / `smoke` / `full` commands in `KNOWLEDGE/environment.md ## Commands` and `## Release and promotion`.
- **Standalone repositories:** Record the tier table, escalation paths, and measurement baseline in `docs/ci-strategy.md` (or the repository's existing engineering docs), paired with automated contract tests so policy drift fails fast.
