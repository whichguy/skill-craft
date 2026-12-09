# Readings behind the message-design review (2026-12-07)

Evidence for `docs/message-design-journal.md`. Three read-only readings, each by a separate agent of the reviewing
session, plus the reviewing session's own measurements. Nothing was run against a model and no file under `skills/`
was changed. Source read: `main` at `5b2bd512afd876369bfb0fa51ba82c649ec28176` (released ShipLoop 2.27.5, release
commit `53ce0ee63aac9864fcfb25447d2ab7e7d3e7c127`).

## 1. What prints (reviewing session, measured)

Rendered with `shiploop_prompts.prompt(<stage>)` (default options), Python run with `-B`.

| Stage | Duty text, characters | Channel ladder printed | Safeguard list printed | `INTERACTION_DESIGN` printed |
|---|---|---|---|---|
| discovery | 9,486 | no | no | no |
| research | 5,371 | no | no | no |
| spec | 17,750 | no | no | no |
| plan | 21,257 | once (duty item 8) | once | no |
| step-plan | 18,036 | no | once | no |
| implement | 8,931 | no | no | no |

- `INTERACTION_DESIGN` is 5,826 characters and prints in no packet. `_prompt_parts` says the shared blocks were
  "folded into the duties" in the packet re-cut of 2026-10-11 and "the constants stay as the one worded copy". Its
  only reader in `skills/shiploop/scripts/` is `_stage_texts("*")`, the import-time swap check. Three tests pin its
  wording (`test/shiploop-discovery.test.py`, `test/shiploop-guidance.test.py`, `test/shiploop-quality.test.py`) and
  the `rubric-eval` skill card uses it as its example of a symbol to compare.
- Spec duty item 9 (state and information lifecycle, with the four passes) is 9,127 characters, just over half of the
  spec duty text. Plan duty item 8 (interaction structure) is 4,478.
- The "Interaction design guide" a duty names is a path the packet prints
  (`shiploop_reference.POLICIES`: `behavioral-requirements.md#actors-channels-and-state-ownership`); the model has to
  open it. "Behavior-model guidance" (sequence flows, states and transitions) is the same kind of path at the spec
  stage (`STAGE_REFERENCES["spec"]`).

## 2. Census of eight built designs (Sonnet agent, files read under `~/e2e-runs/`)

Runs: the newest per distinct case that has design files. Design files (`docs/shiploop/architecture.md`, `spec.md`)
and the plan result's W1 `concerns` rows were read whole for all eight; built code at grep level only.

| | Run (folder under `~/e2e-runs/`) | Date | Host and model |
|---|---|---|---|
| A | `prodlook-20261207/base-battleship-sonnet-1` | 2026-12-07 | Claude, Sonnet 5.5 medium |
| B | `prodlook-20261207/base-battleship-sol-1` | 2026-12-07 | Codex, Sol 6.2 medium |
| C | `prodlook-20261207/base-battleship-sol-2` | 2026-12-07 | Codex, Sol 6.2 medium |
| D | `sail-first2-20261206-2110/live/battleship-c1` | 2026-12-06 | Antigravity, Neon |
| E | `sail-first2-20261206-2110/live/battleship-c3` | 2026-12-07 | Antigravity, Neon |
| F | `sail-pass-20261202-135838/live/checkers-c3` (two players, one page) | 2026-12-03 | Antigravity, Neon |
| G | `followup-audit-20261129/live/seat-reservations-ag-01` (concurrent clients, SQLite) | 2026-11-29 | Antigravity, Neon |
| H | `cloudybot-campaign-20261129-run08/live/run-08` (Salesforce, five work items) | 2026-11-29 | Antigravity, Neon |

The ShipLoop version is not recorded in the files read. No run of the `hive` or `breezybot` cases had design files
yet (a `breezybot` campaign of another session was in progress).

### Messages and state

| Run | `### Design basis` | Named messages | State list or transition table | Message tied to the change it causes | Channel with reason | Delivery decisions | `messaging` / `state` / `concurrency` / `api` rows (W1) |
|---|---|---|---|---|---|---|---|
| A | yes, about 6 lines | 3 routes, 3 error codes | none | no | "request/response, no polling or cache" | lost game gives 404; one shot in flight; stale reply ignored | no / yes / yes / yes |
| B | no heading | 2 routes | none (its T- IDs are tests) | no | none | idempotent retry | no / yes / yes / yes |
| C | yes, about 4 lines | 3 routes | none ("a synchronous transition" in prose) | no | "same-origin HTTP with no polling" | retry of a lost shot reply | no / yes / yes / yes |
| D | yes, 5 bullets | 3 routes and statuses | none | no | "zero WebSockets/polling/background workers" | repeated shot is idempotent | no / yes / yes / yes |
| E | yes, 3 bullets | 3 routes and statuses | none | partly ("shots after gameOver fail with 409") | "No WebSocket/SSE push" | idempotent duplicate; stale New Game token | no / yes / yes / yes |
| F | yes, 4 bullets | 4 routes | fields named (`turn`, `mustJumpFrom`, `winner`), no table | partly (illegal move leaves the turn) | "No polling, WebSockets" (one shared page) | in-flight lock; nothing on reconnect | no / yes / yes / yes |
| G | yes, 3 bullets | 3 routes and statuses | none | partly (409 when seats are short) | HTTP only | WAL, `BEGIN IMMEDIATE`, conditional `UPDATE` | no / yes / yes / yes |
| H | yes, long | many (Idempotency-Key, Steer / Do next / Stop, Needs You) | status names only | partly (stale `Revision__c` gives a conflict) | no per-hop reasons | Idempotency-Key, `Uncertain` read-back, stale-lease recovery | W1 no / yes / no / yes; W3 to W5 all yes |

Reasons given for `messaging: no`: "no messages or events" (A), "No messages or notifications" (C), "Single-player
synchronous HTTP request/response only" (D), "Local synchronous HTTP request/response only" (F).

Built code (grep level): in A to G the rules sit in one module that the routes call (`fire` in `lib/game.js`,
`applyMove` in `src/checkers.js`, a `ReservationStore`). In H, 14 distinct non-test Apex classes assign a literal to
`Status__c` (counted by the reviewing session in the run's `work/force-app/main/default`); no single place applies a
status change.

Patterns:
- Present in every run: a channel statement (request/response) and a list of routes; one-line idempotency or
  in-flight rules.
- Absent in every run: a list of states, a transition table, F- or T- IDs from the behaviour-model guide, what an
  acknowledgment means, a rule for late or out-of-order arrival, a reconnect or resync rule.
- No run with `messaging: no` was given a WebSocket, server-sent events, a queue or a broker. H got Queueable chains
  because its request required them.
- F is a two-player game with no rule for simultaneous actions or a second tab.
- The sample is seven small request/response products and one multi-hop product. It says little about multi-client
  browser products.

### Observability

| Run | `observability` row (W1) | Recorded at discovery | In architecture.md or environment.md | Built (grep level) | Operations stage said |
|---|---|---|---|---|---|
| A | yes: "startup line with the port and a logged message on unexpected errors" | nothing | environment.md: "no monitoring or log store"; failures to stderr | `console.error` in three places; no health check, request ID or telemetry dependency | "Monitoring/alerting N/A: a hand-started local process" |
| B | yes: "Startup logs the bound port and page shows request failures." | nothing | nothing | one `console.log` of the port | the process prints its port |
| C | yes: "Browser status and JSON error responses" | nothing | nothing | `console.error(error)` and a port line | not confirmed |
| D | yes: "Server startup logs listening port; API errors return structured JSON error messages." | nothing | one bullet (text not read) | one startup `console.log` | "Confirmed operational readiness" |
| E | no: "structured error JSON and node:test output suffice" | nothing | nothing | one startup `console.log` | remote alerting "justified N/A" |
| F | yes: startup address logged; descriptive error strings | nothing | nothing | one startup `console.log` | not confirmed |
| G | yes: access logs suppressed "to prevent subprocess pipe deadlocks" | nothing | nothing | access logs silenced; a stderr startup error only | "hosted monitoring/auth N/A" |
| H | yes in W1 to W5 (an append-only activity log object, run history, an inspector) | platform probes only | a health check route planned | an activity-log service class; a `requestId` | "Confirmed operational monitoring, audit logging, recovery" |

Patterns: seven of eight mark the row `yes`, and what is built is a startup line plus error text. No run but H has a
logger, a health check, or a request or correlation ID. No discovery recorded anything to reuse, and none recorded
that it had looked and found nothing. G ships with less logging than its runtime's default.

## 3. History of the definitions (Opus agent, commit messages and journals)

| Date | Commit | What changed | What was measured |
|---|---|---|---|
| 2026-09-17 | `0beaa6c11e107cedf1bb1b76dd1f40ccad812297` | guide section "Actors, channels, and state ownership" | four cold-reader scenarios, no live run |
| 2026-09-17 | `855040644721fd5451c3fd86e522e4499a8ebcad` | "Incoming events, connections, and state agreement" | two fixtures; its message notes a printed locator "does not prove that a model read it" |
| 2026-09-19 | `ce524d9442e257a9625aab883144984cea245bd4` | service discovery (asynchronous completion, cache) | hermetic tests only |
| 2026-09-26 | `01adfbb89e3b7d55e09076086a569face60f885b` | "State and information lifecycle" paragraph | Sonnet, plans only: end of life 2 of 9 to 9 of 9; side effect: solo games moved to the server 8 of 9 (was 1 of 9) |
| 2026-09-26 | `34c52d990d5b21f701f0c429f397d68ae4085292` | candidate channel ladder, not shipped | 112 plans: proportion 0.86 to 0.96, personal data 0.79 to 0.57 |
| 2026-09-27 | `ed92839b72bd47f244eb00578fcf65bbc3fd82de` | shipped wording: simplest placement, lightest channel, a floor of safeguards | 624 plans: overbuilt placement 9 to 3 |
| 2026-10-11 | `348b593273cd488475bdce7dc40f86cdd7be7f0f` | interaction text moved out of packets into the duties | character counts. *Corrected 2026-12-07: the file at this commit still appends `INTERACTION_DESIGN` to the planning packets; `153139f173e57fe8838899dc534b8ca3cc2f2c2d`, its descendant in the same series and of the same day, removed that line (journal section 4).* |
| 2026-10-17 | `36bc49d9f31c27e9bfda62629a8abf1fa4f3f63f` | step-plan interaction bullet and cue words restored | head sizes; "A pointer to a reference is not a substitute for an obligation" |
| 2026-10-20 | `fff7fa13fd537d7152e9d71a476b716e4f5e6839` | the concern rows | a free-text duty had been skipped in 4 of 4 step plans; structure gate only |
| 2026-11-25 | `119ff74f01612b54c23ceb2ca0c45476665af128` | spec duty 9's four passes | 14 specs on one model, spec level only, evidence outside the repository |
| 2026-11-29 | `269fea624ff9a81016dfac3efb59d94a22861330` | state ladder, "data-in/events-out", "no second store or broker" | 124 paired plans judged on the pillars the text adds; one plan added a Redis limiter nobody asked for |
| 2026-11-29 | `7e8d8cd35f01edd76ff13dccb6e7a9c3e7ef271f` | rate limits off the read path; replay-safe idempotency | 40 plans |

What the journals say (read by the reviewing session where marked "checked"):
- A guide that is only named is rarely opened in real deliveries: `behavioral-requirements.md` in 0 of 26 Sol and 0
  of 9 Sonnet deliveries, against 116 to 120 of 120 bench sessions (`docs/spec-elaboration-journal.md`, the table
  under "Real builders rarely open the spec guides"; checked). Pasting its behaviour-model text into the spec packet
  did not make specs fuller (same journal, sections 47 and 49).
- On Sol, the result template and refusals arrive reliably; duty prose at the plan stage in 6 of 12 sessions
  (`docs/platform-knowledge-journal.md`, section 53).
- Every measurement of this wording was taken on plans or specs. No controlled reading shows a wording change in
  these definitions changing a built product.
- Built products with state defects: ShipLoop's Grokbot build let a second Enter decide the next proposal and left a
  reply pending for good after a storage failure; a Ratchet build let two processes confirm the same order
  (`docs/ratchet-vs-shiploop-journal.md`; lines checked).
- Added text displaces neighbouring text: in the architecture-rubric rounds, text on channels cost safeguards
  (`docs/shiploop-architecture-rubric-results-2026-09-26.md`).
- Owner rule recorded in `e18cbce9ec577a61a8cdea353c6794804b09f1d9` (2026-09-27): rigour is expected even for a
  small request; only unrequested capability (features, stores, services, sign-in, user-facing channels) is
  overbuilding.
- No owner decision on message-oriented design was found before 2026-12-07.
