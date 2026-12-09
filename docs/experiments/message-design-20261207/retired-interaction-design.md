# The retired `INTERACTION_DESIGN` constant: where each of its rules prints now (2026-12-07)

Evidence for `docs/message-design-journal.md`, change H1 (decision D4). `INTERACTION_DESIGN` was a 5,826-character
string constant in `skills/shiploop/scripts/shiploop_prompts.py`. Since commit
`153139f173e57fe8838899dc534b8ca3cc2f2c2d` (packet re-cut, 2026-10-11) its text was folded into the stage duties and
the constant printed in no packet; its only reader was the import-time swap check (`_stage_texts("*")`), where it
matched nothing. This file keeps its full wording (verbatim, at the end) and records, rule by rule, where the same
obligation is printed or written today, so retiring it loses no wording.

**Method.** Source: branch `message-design-3fc967` at `fa65e2e7ec584490de093747b74e5b4c04559cef`, before the
removal. Every printed text was rendered with `shiploop_prompts.prompt(stage)` for all 23 stages and the three
delegations, `improve_prompt(stage)`, the review focuses and the run reference file (`shiploop_reference.render`).
Each rule's key phrases were searched in those texts and in `skills/shiploop/references/*.md` with whitespace
collapsed and case ignored; each hit was then read in context. "Same words" means the phrase prints nearly verbatim;
"other words" means the same obligation in different wording, with any difference named.

Places cited (all printed unless marked):

- **discovery 13**, **research 10**, **spec 9** (including its Pass 1), **plan 7**, **plan 8**, **plan 10**,
  **intake 6**: items of `DUTIES[<stage>]`, printed in `prompt(<stage>)`.
- **step-plan bullet**: `_PLAN_RECORD_INTERACTIONS`, printed in `prompt("step-plan")` when `names_interactions` finds a
  cue (the default).
- **CODE_CRAFT n**: rule n of `CODE_CRAFT`, printed in `prompt("implement")` and in the step and end review focuses.
- **Improve inputs**: `IMPROVE_REVIEW_INPUTS_HEAD`, carried by `skills/improve/references/shiploop-review-inputs.md`
  (read by every Improve review; not in a producer packet).
- **Guide**: `skills/shiploop/references/behavioral-requirements.md` (the Interaction design guide); a path the packet
  names, not printed text.

## Summary

- 40 rules (sentences, or clauses of the long sentences and of the placement ladder).
- 39 are printed today, in the same or other words, in the duties of intake, discovery, research, spec, plan
  and step-plan, some also in `CODE_CRAFT`; most also stand in the Guide.
- **1 rule is printed nowhere and written nowhere** (rule 27): the general clause that simplicity, native leverage and
  scale/quota calibration change machinery and intensity but never safeguards, durability, accessibility or
  correctness. Its safeguard list prints (plan 8, "safeguards at every placement"), and durability prints as
  "persisting acknowledged state/audit records durably before replying"; the statement that accessibility and
  correctness are never traded for simplicity is in no packet and no reference file.
- Details lost with the constant (examples and qualifiers; the rule they belong to prints): the end-state examples
  "finished, abandoned, expired" (rule 11); "from their documentation, configuration and code" (rule 14); "ephemeral
  view state, unsent drafts" and "no cross-device or hidden-opponent state" as rung (a) examples (rule 17);
  "atomic write-rename", "append-only" and "so concurrent edits never clobber" (rule 19); "embedded WAL SQLite" (rule
  20); the adjective "elegant" in a printed text (rule 22; the Guide has it); "(`1` target, `1` operation, read-only
  diff preview)" in a printed text (rule 24; the Guide has it word for word). Two printed forms are narrower than the
  constant: spec 9 limits "add no identity, sharing or persistence" to "a standalone single-user request" and records
  the default in `defaults`, not the summary (rule 15).

## Rules

| # | Rule (the constant's words, shortened only where marked) | Where it prints or is written now |
|---|---|---|
| 1 | During discovery, research, spec development, global planning and step planning, use the Interaction design guide and its incoming-events, UI-specific planning and review sections as applicable. | Other words: discovery 13, research 10, spec 9 and plan 8 each name "(Interaction design guide)"; step-plan bullet "rechecking the Interaction design guide's matching subsections". The section names print only in Improve inputs ("including UI-specific planning"). Guide: section "Actors, channels, and state ownership" names the stages. |
| 2 | Identify actors, channels, incoming/outgoing events, connection lifecycle and state ownership; retain the existing baseline/delta. | Same words: discovery 13 and research 10 ("actors, channels, events, connection lifecycle, state ownership"); plan 8 and step-plan bullet ("baseline and delta"). Guide items 1 to 3. |
| 3 | For affected UI, read and apply suitable design guidance before consequential decisions; record its identity/version or digest, or the repository-guidance fallback. | Same words: discovery 13 ("the design guidance and its identity, version or digest, or the repository fallback"), plan 8, step-plan bullet. |
| 4 | Establish or preserve component, interaction and skin premises, truthful async feedback and deployment fit. | Same words: spec 9 (premises, truthful async feedback), plan 8 (premises, deployment fit), step-plan bullet (premises). |
| 5 | Prefer existing capabilities; no UI does not skip applicable machine interactions. | Other words: research 9 "Reuse native facilities", plan 8 "Reuse accepted choices for unaffected scope", CODE_CRAFT 9 "Reuse unchanged"; Guide item 2 "preferring existing capabilities". Second half, same words: discovery 13 "No UI still has machine interactions." |
| 6 | Put exact source/section locators and short decisions in each affected work-item context and evidence_refs, including planned check locators, for cold recovery. | Same words: plan 8 ("put it, with planned check locators, in that item's `context` and `evidence_refs`"), plan 10. Guide: "Carry their path/section locators into the plan and affected work-item context". |
| 7 | Do not start a nested review. | Same words: plan 8 "Start no nested review." |
| 8 | For each piece of state the request involves, in proportion to the request: its authoritative owner and where it lives. | Same words: spec 9 "Per piece of state: owner and location", "in proportion to the request". |
| 9 | Who may read it: information one user must not see stays off that user's client; what a lone user could only misuse against themselves may stay. | Same words: spec 9. |
| 10 | How simultaneous changes are resolved. | Same words: spec 9 "how simultaneous changes resolve". |
| 11 | What ends it (finished, abandoned, expired) and what removes it. | Same words without the examples: spec 9 "what ends and removes it"; intake 6 "its lifetime and what ends it". |
| 12 | Which runtime quotas or limits it meets. | Same words: spec 9 "the runtime quotas it meets". |
| 13 | For personal or secret data: where it is shown, stored and logged, how long kept, how removed. | Same words: spec 9 (and adds "never echo stored secrets back to clients or logs"). |
| 14 | Map each to what the runtime and the project's own layers already offer, from their documentation, configuration and code. | Same words, shorter: spec 9 "Map each to what the runtime offers"; discovery 13 and research 10 "runtime and project-layer offers". |
| 15 | Do not add identity, sharing or persistence the request does not call for; when open, take the default, record it as an assumption in the summary, and continue. | Other words, narrower: spec 9 "Add no identity, sharing or persistence a standalone single-user request does not need; record a default for an open choice in `defaults`". The default-and-continue rule also prints in STAGE_RULES ("take the best default and record it as an assumption"). |
| 16 | Choose the simplest placement and state rung that meets the request. | Same words: plan 8 "placement and state ladder: the simplest rung that meets KNOWLEDGE/spec.md". |
| 17 | (a) Browser/UI state only (memory, URL state, origin storage) for ephemeral view state, unsent drafts, and single-user games or tools with no cross-device or hidden-opponent state. | Same rule: plan 8 "A single-user game or tool with no shared or lasting state runs entirely in the client (memory, URL or origin storage)". Guide item 3 (transient presentation state, local memory). |
| 18 | (b) Destination-native stores, identity, objects, schemas and async primitives first at equivalent effort; only the companion services volume requires; no second store or broker; batch remote calls within quotas; persist acknowledged state and audit records before replying (`waitUntil` only for low-volume non-durable notifications); operator CLI/jobs, not an admin UI, for a one-off migration. | Same words: plan 8; short form CODE_CRAFT 11 "Destination-native stores when equivalent (no second store/broker)". |
| 19 | (c) Inspectable files first (atomic write-rename JSON, append-only JSONL, Markdown/YAML with a schema and single-writer lock or atomic conditional CAS) on a general runtime without a native store at modest volume/concurrency. | Same words, shorter: plan 8 "plain inspectable files first (atomic JSON/JSONL, Markdown/YAML with single-writer lock or atomic conditional CAS) at modest volume/concurrency"; CODE_CRAFT 11 "locked/CAS files first". |
| 20 | (d) Structured database (embedded WAL SQLite or relational/indexed) with `expand -> backfill -> contract` migrations as contention, queries, transactions or scale outgrow files. | Same words, without the SQLite example: plan 8; CODE_CRAFT 11 "DB as complexity grows". |
| 21 | Decouple API/domain contracts from UI views so callers, automations and the UI share one authoritative backend seam (no core business rules in UI click handlers). | Other words: plan 7 "Keep core domain rules ... behind explicit API/service contracts when both API and UI surfaces exist (so external/CLI callers, automations, tests, and UI views share one authoritative seam)"; CODE_CRAFT 8 "keep domain rules in pure modules behind clean API/service contracts ... routes, UI handlers, callbacks and jobs turn their input into that message and call it". |
| 22 | Default UI to an elegant, expressive, accessible experience composed of small `data-in/events-out` primitives. | Other words: plan 8 "defaults to an ambitious, highly interactive design ... composed from small reusable primitives decoupled from backend API/domain logic"; spec 6 (visual system, visible focus, WCAG AA); CODE_CRAFT 9 "`data-in/events-out` UI over mode flags". Guide (UI-specific planning) has "elegant". |
| 23 | Calibrate runtime intensity to target scale and host quotas (rich on local/team targets; windowed views, cursor pagination, debounced/batched RPCs on high-volume or quota-bound targets), recording why. | Same words: plan 8 "intensity-tuned for target scale or remote host quotas (virtualized/windowed lists, cursor pagination, debounced or batched server/RPC updates ... keeping full richness on small/team targets), with the reason". |
| 24 | When a terse request places a capability inside a host platform or multi-subsystem app, ground why it lives in that host at single-item cardinality (`1` target, `1` operation, read-only diff preview). | Other words: intake 6 ("why it lives in that host versus standalone (adopting single-item `cardinality = 1` host-context reads ...)"), spec 9 Pass 1. The parenthesis word for word: Guide, "Incoming events, connections, and state agreement". |
| 25 | Keep Day-0 operator readiness verification for a new external provider (reuse configured host subsystems as-is), caller-scoped host-context reads, and human-confirmed safety before agent-proposed, irreversible or cross-entity writes. | Same words: intake 6 ("Day-0 readiness verification when introducing a new external provider, and human-confirmed write previews before agent-proposed, irreversible or cross-entity mutations ... reusing already-configured host subsystems as-is"); spec 9 Pass 1 ("caller-scoped host-context reads"). Guide: "Configuration scopes and Day-0 guided setup". |
| 26 | Exclude unrequested external channels, batching or adjacent products. | Same words: intake 6 and spec 9 ("excluding unrequested channels, batching or adjacent products"). |
| 27 | **Simplicity, native leverage and scale/quota calibration alter machinery and intensity, never safeguards, durability, accessibility or correctness.** | **NOWHERE as a rule.** Plan 8 prints the list that follows under "safeguards at every placement:"; durability prints as plan 8's "persisting acknowledged state/audit records durably before replying". No packet and no reference file says that accessibility and correctness are never traded for simplicity or native leverage. |
| 28 | At every placement keep the personal-data handling above. | Same words: plan 8 "KNOWLEDGE/spec.md's personal-data handling". |
| 29 | Server-side authorization (and CRUD/FLS) on every action by an untrusted caller. | Same words: plan 8 ("a caller the product does not control"); step-plan duty (CRUD/FLS). |
| 30 | Inbound webhook/RPC caller auth. | Same words: plan 8. |
| 31 | Replay-safe idempotency on retried mutations (stored outcome before OCC checks, terminal state not mutated). | Same words: plan 8; step-plan duty "replay-safe idempotent writes". |
| 32 | Input validation. | Same words: plan 8. |
| 33 | Outbound webhook URL/SSRF guards. | Same words: plan 8, step-plan duty. |
| 34 | Request body/payload/query bounds. | Same words: plan 8. |
| 35 | Server-side rate/abuse limits on exposed endpoints (edge/LB or bounded in-memory buckets on GET hot paths; never synchronous primary-DB writes per GET). | Same words: plan 8; step-plan duty. |
| 36 | A record of every background or asynchronous failure that reaches whoever must act. | Same words: plan 8 "a record of every background or async failure that reaches whoever must act". |
| 37 | Per hop, the lightest channel that meets the stated freshness: request/response; polling at a stated interval; email or platform notification for changes hours apart; SSE, WebSockets or push only when seconds matter. | Same words: plan 8 "Channel: per hop the lightest that meets the stated freshness (...)", which adds an in-process call and a queue or job for a chain. Guide item 2. |
| 38 | After a push, poll gap or reconnect, read the authoritative state back. | Same words: plan 8. |
| 39 | Cache only derived data, in the runtime's cache, with an expiry matching the allowed staleness. | Same words: plan 8. |
| 40 | State each channel's and cache's cost against the runtime's quotas. | Same words: plan 8 "State each channel's and cache's quota cost". |

## The constant's full text, verbatim

As defined in `skills/shiploop/scripts/shiploop_prompts.py` at `fa65e2e7ec584490de093747b74e5b4c04559cef`
(5,826 characters; two of its lines are long in the source and are kept long here).

```text
During discovery, research, spec development, global planning and step planning,
use the packet's Interaction design guide and its incoming-events, UI-specific planning
and review sections as applicable. Identify actors, channels, incoming/outgoing events,
connection lifecycle and state ownership; retain the existing baseline/delta.
For affected UI, read and apply suitable available design guidance before consequential
decisions; record its identity/version or digest, or the repository-guidance fallback.
Establish or preserve component, interaction and skin premises, truthful async feedback
and deployment fit. Prefer existing capabilities; no UI does not skip applicable
machine interactions. Put exact relevant source/section locators and short decisions
in each affected work-item context and evidence_refs, including planned check locators,
for cold recovery; do not start a nested review.
State and information lifecycle. For each piece of state the request involves,
decide and state, in proportion to the request: its authoritative owner and where
it lives; who may read it (information one user must not see, such as an opponent's
hidden game state or another person's record, stays off that user's client;
information a lone user could only misuse against themselves may stay on their
client); how simultaneous changes are resolved; what ends it (finished, abandoned,
expired) and what removes it; and which runtime quotas or limits it meets. For
personal or secret data, state where it is shown, stored and logged, how long it is
kept, and how it is removed. Map each to what the runtime and the project's own
layers already offer, from their documentation, configuration and code. Do not add
identity, sharing or persistence the request does not call for; when the request
leaves them open, take the default you would choose, record it as an assumption
in the result's summary, and continue.
Choose the simplest placement and state rung that meets the request:
(a) Browser/UI state only (memory, URL state, or origin storage) for ephemeral
view state, unsent drafts, and single-user games or tools with no cross-device
or hidden-opponent state;
(b) Destination-native stores, identity, objects, schemas, and async primitives
first whenever the target platform or repository already provides them at
equivalent effort or value — adopting only companion services (queues, caches,
schedulers) the workload's volume requires, adding no second store or broker when
an existing database suffices, batching remote calls within host quotas,
persisting acknowledged state and required audit records durably before
replying (direct/`waitUntil` only for low-volume non-durable side notifications),
and using operator CLI/jobs rather than inventing an admin UI for a one-off
migration;
(c) Inspectable files first (atomic write-rename JSON, append-only JSONL,
Markdown/YAML with a clear schema and single-writer lock or atomic conditional CAS so
concurrent edits never clobber) when durable data-store state is needed on a
general runtime without a native store and volume/concurrency are modest;
(d) Structured database upgrade (embedded WAL SQLite or relational/indexed DB,
with forward-compatible `expand -> backfill -> contract` migrations) as
multi-writer contention, indexed/relational queries, transactional invariants,
or scale outgrow flat files.
Decouple API/domain contracts from UI views so external callers, automations,
and the UI share one authoritative backend seam (zero core business rules buried
in UI click handlers). Default UI to an elegant, expressive, accessible
experience composed of small `data-in/events-out` primitives; calibrate runtime
intensity to target scale and remote host quotas (instant tactile richness on
local/team targets vs. windowed/virtualized views, cursor pagination, and
debounced/batched RPCs on high-volume or quota-constrained targets, recording why). When a terse request places a capability inside an
existing host platform or multi-subsystem application, ground why it lives in
that host at single-item cardinality (`1` target, `1` operation, read-only diff
preview): keep Day-0 operator readiness verification when introducing a new
external provider or unconfigured integration (reusing already-configured host
subsystems as-is), caller-scoped host-context reads, and human-confirmed mutation
safety before agent-proposed, irreversible or cross-entity writes, while
excluding unrequested external channels, batching or adjacent products.
Simplicity, native leverage, and scale/quota calibration alter machinery and intensity, never safeguards, durability, accessibility or correctness: at every placement, keep the personal-data handling above, server-side authorization (and CRUD/FLS where applicable) on every action by an untrusted caller, inbound webhook/RPC caller auth, replay-safe idempotency on retried mutations (returning stored outcome before OCC checks without mutating terminal state), input validation, outbound webhook URL/SSRF guards, request body/payload/query bounds, and server-side rate/abuse limits on exposed HTTP/API/RPC endpoints (edge/LB or bounded in-memory buckets on read/GET hot paths — never synchronous primary-DB writes per GET), and a
record of every background or asynchronous failure that reaches whoever must act. For each hop, pick the lightest channel that meets the
freshness the request states: request/response; polling at a stated interval;
email or platform notification for changes hours apart; server-sent events,
WebSockets or platform push only when seconds matter. After a push, poll gap or
reconnect, read the authoritative state back. Cache only derived data, in the
runtime's cache, with an expiry that matches the staleness the request allows.
State each channel's and cache's cost against the runtime's quotas.
```
