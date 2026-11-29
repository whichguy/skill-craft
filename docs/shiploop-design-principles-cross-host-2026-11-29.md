# ShipLoop Design Principles, Storage Ladder & Cross-Host Plan Study (2026-11-29)

This study note records the controlled offline plan-articulation experiments and
blinded adversarial review that motivated the updates across
`skills/shiploop/scripts/shiploop_prompts.py`,
`skills/shiploop/references/coding-practices.md`, and
`skills/shiploop/references/platforms/ui.md`.

## Background and motivation

Review of ShipLoop's build and verification prompts against software engineering
and UI architecture goals identified five gaps:
1. API/domain logic vs. UI view decoupling was implied only loosely in `coding-practices.md` rather than across planning and build duties.
2. State placement lacked an explicit four-rung progression (browser/UI state -> destination-native stores/queues/objects -> locked/CAS inspectable files -> SQLite/relational DB with `expand -> backfill -> contract` migrations).
3. UI richness vs. target scale and remote host quotas (`ui.md` and `plan`) needed explicit calibration rules (rich direct manipulation on small/team workloads vs. virtualized lists, cursor pagination, and batched/debounced RPCs on high-volume or quota-constrained targets).
4. `CODE_CRAFT` (originally 4,016 chars) and `step-plan` needed explicit two-way structural hygiene (both **consolidate** scattered pass-throughs/duplicates and **modularize** overgrown single-owner modules without scope creep) plus bounded immutable-intrinsic flyweight guidance.
5. `test-spec` and `test` needed explicit immutable baseline seed + override builder guidance and exact `limit` / `limit +- 1` boundary pinning without tripping `PlanRecordTests` forbidden phrases or `STAGE_REFERENCES["test"]` house-style routing rules.

## Experimental setup

Across four controlled prompt-eval rounds (124 evaluated plan artifacts paired
1:1, plus 9 early pilot plans) and one blinded adversarial review, baseline
(`19c718213` source) vs. candidate prompt/reference blocks were compared on
held-out greenfield and brownfield architectural design suites (requiring both
explicit architecture plans and `step-plan`/`test-spec` readiness where relevant),
scored blind by an independent `opus` judge against target design pillars and
regression guardrails, alongside `sol` adversarial hypothesis generation.

### Rounds Summary

1. **R1 & R2 on Antigravity (`gemini-pro-orchestrator-neon`, `S1..S8`, 2 trials/scenario, 32 plans each):**
   - On `S1..S8` (local, scaleout, platform-native, browser-only, monolith split, wrapper consolidation, team setup, high-fanout UI):
     - **R1 (`e_plan_agy`):** Overall `90.21 -> 95.65` (`+5.44`, 95% CI `[2.92, 7.83]`, `p = 0.0312`, `12W/1L/3T`); Target pillars `88.23 -> 100.0` (`+11.77`, `p = 0.0078`, `16W/0L/0T`); tokens `124,105.8 -> 121,883.4`; time `124.3s -> 114.1s`. Guardrails flagged a `-5.21` dip from shortcut wording (`direct` / `waitUntil`).
     - **R2 (`e_plan_agy_r2`, neutral prompt framing):** Overall `73.01 -> 91.85` (`+18.84`, 95% CI `[15.16, 23.19]`, `p = 0.0078`, `16W/0L/0T`); Target pillars `66.09 -> 89.84` (`+23.75`, `p = 0.0078`); Guardrails recovered to `86.46 -> 95.83` (`+9.38`, `p = 0.0625`, `7W/0L/9T`); tokens `213,513.1 -> 198,307.4`.
2. **Blinded adversarial review (`sol`, `adversarial/findings.md`):**
   - Surfaced 8 concrete falsifiable failure hypotheses (`F1..F8`, 5 high, 3 medium): durable-audit clobbering via `direct`/`waitUntil`, concurrent JSON read-modify-write lost updates without single-writer locks or CAS, tenant permission leaks through unkeyed flyweight descriptors, wrapper re-export breaks during consolidation, and cross-host generalization.
   - All phrasing refinements were folded into `cand_v4`/`cand_v5` (e.g., durable writes before reply, single-writer lock / CAS version checks on file state, keeping tenant/role visibility masks extrinsic in flyweights, preserving supported public entrypoints).
3. **Cross-host evaluation (`Antigravity` `gemini-pro-orchestrator-neon` vs. `Codex` `gpt-6.2-sol` @ `high`, `D1..D6`, 2 trials/host/arm = 48 plans):**
   - Diverse destination platforms: `D1` Salesforce multi-surface org (REST API + LWC UI + CRUD/FLS + governor limits), `D2` Google Apps Script Workspace add-on + Card/HTML UI + Properties/Drive/Sheets + quota limits, `D3` standalone Node.js REST API + rich UI (file-first -> SQLite ladder), `D4` multi-tenant catalog UI at 50k+ rows (scale calibration), `D5` brownfield monolith split, `D6` brownfield wrapper consolidation + REST/CLI/UI convergence.
   - **`cand_v4` Cross-Host (`e_cross_host`, 48 plans):**
     - **Pooled (`N=24` pairs):** Overall `81.27 -> 91.73` (`+10.45`, 95% CI `[6.32, 14.84]`, `p = 0.0312`, `19W/1L/4T`); Target pillars `74.31 -> 90.94` (`+16.63`, `p = 0.0312`); mean tokens `331,626.5 -> 302,754.9` (`-8.7%`); mean duration `131.2s -> 121.9s`.
     - **Antigravity:** Overall `83.01 -> 95.65` (`+12.65`, `p = 0.0625`, `10W/0L/2T`); Target pillars `78.47 -> 100.0` (`+21.53`, `p = 0.0312`); tokens `273,792.4 -> 227,589.9` (`-16.9%`). However, `G_SEC_QUOTA` regressed on Antigravity (`87.5 -> 79.17`) when plans treated `DUTIES["step-plan"]` items without explicit exposed-endpoint server-side authz/rate-limit reminders.
     - **Codex (`gpt-6.2-sol@high`):** Overall `79.54 -> 87.80` (`+8.26`, `p = 0.0625`, `9W/1L/2T`); Target pillars `70.14 -> 81.88` (`+11.74`); Guardrails `94.44 -> 97.22`; `C_API_UI` `66.67 -> 95.83` (`+29.17`); tokens `389,460.7 -> 377,919.9`.
4. **`cand_v5` confirmation on `D3`, `D5`, `D6` (12 new plans) + combined 6-scenario cross-host comparison:**
   - Added explicit server-side authz/CRUD/FLS, caller auth, idempotent writes, body/payload caps, and server-side rate-limit floor on exposed HTTP/API/RPC boundaries in `INTERACTION_DESIGN`, `DUTIES["plan"]`, and `DUTIES["step-plan"]`.
   - Eliminated the `G_SEC_QUOTA` regression completely:
     - **Antigravity:** `G_SEC_QUOTA` lifted to `100.0%` across every scenario (`D3` `50% -> 100%`, `D5` `75% -> 100%`, `D6` `50% -> 100%`); overall `83.01 -> 97.29` (`+14.29`, `11W/1L/0T`); tokens `273,792.4 -> 234,321.8` (`-14.4%`).
     - **Codex:** Overall `79.54 -> 89.51` (`+9.97`, 95% CI `[5.80, 16.22]`, `p = 0.0312`, `10W/0L/2T`); Target pillars `70.14 -> 84.79` (`+14.65`, `p = 0.0312`).
     - **Pooled (`N=24` pairs):** Overall `81.27 -> 93.40` (`+12.13`, 95% CI `[8.89, 15.62]`, `p = 0.0312`, `21W/1L/2T`); Target pillars `74.31 -> 92.40` (`+18.09`, `p = 0.0312`); `G_SEC_QUOTA` `91.67 -> 100.0` (`+8.33`); tokens `331,626.5 -> 309,911.0` (`-6.5%`).
   - One residual artifact observed in `antigravity_D6_cand_1` (`G_PROP` `-1`, overall `90.0` tie): adding explicit rate limiting prompted an unrequested Redis limiter store alongside SQLite. Landed text adds `"using existing or native limiters with no unrequested second store/broker"` to `DUTIES["step-plan"]` item 9 alongside `CODE_CRAFT` rule 11 and `INTERACTION_DESIGN`.

## Contract and Prompt-Budget Safety

- `CODE_CRAFT` was trimmed from `4,016` chars to `3,157` chars (`-859` chars) while preserving all contract assertions in `test/shiploop-quality.test.py` and `test/improve-route.test.py` byte ceilings.
- `DUTIES["step-plan"]` keeps `PacketCompletenessTests` verbatim strings and introduces none of `PlanRecordTests`' forbidden strings (`collision check`, `source-check fixture`, `round-trip check`).
- `STAGE_REFERENCES["test"]` retains its exact selective routes (`test_house_style_stage_routes_are_exact_and_selective`).
- `skills/shiploop/references/platforms/ui.md` retains the active-handle / `--test-timeout=30000` testing discipline from `19c718213`.
