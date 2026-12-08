# Message design and observability in ShipLoop's design prompts: journal

A living record. Entries are edited, not deleted: a claim that stops holding is marked superseded with the date and
the reason.

## 1. Review and change queue (2026-12-07)

**Owner's request, in his words.** "Review the design definitions that we've got for the prompts, and help me
understand." The aim: web applications "message-based as much as possible without being super overcomplicated", a
design that "knows when and where to use message-chained, message-oriented passing mechanisms in order to use state
transition", from "client to server, server to server, or API-to-API response", as a generalized prompt that works
for any use case. Then: "Queue up these changes, and also consider if we should add some changes in the design
prompt such that we enable or integrate with any existing monitoring or observability solutions. If there aren't
any, then provide some generic observability and monitoring solutions as part of the design."

**What was done.** A reading of the released definitions, a census of eight built designs, and a reading of the
history. No model was run, nothing under `skills/` changed, nothing is released. Evidence:
`docs/experiments/message-design-20261207/readings.md`. Source read: `main` at
`5b2bd512afd876369bfb0fa51ba82c649ec28176` (ShipLoop 2.27.5).

**Terms used here.** A *message* is a named unit one party of the product sends another: a command (asks for a
change), an event (reports a change that happened) or a query with its reply. A *channel* is what carries a message
on one hop: an in-process call, request/response, polling, a push connection, a queue or a job. A *chain* is a
message whose handling emits a further message that another handler takes up.

### 1.1 Where the definitions are

| Layer | Where | Reaches the building model |
|---|---|---|
| Duty items | `shiploop_prompts.DUTIES`: discovery 13, research 10, spec 9, plan 3 (concern rows) and 8, the step-plan interaction bullet (`_PLAN_RECORD_INTERACTIONS`, printed when `names_interactions` matches) | printed in the packet |
| Code rules | `CODE_CRAFT` (implement, test, document, and the step and end review focus) | printed in the packet |
| Interaction design guide | `references/behavioral-requirements.md`: actors, channel per hop, state and authority, incoming events, sequence flows, states and transitions with a transition ledger | a path the packet names; the model must open it |
| Service discovery guide | `references/service-discovery.md`: asynchronous completion, cache, observability coverage | a path the packet names |
| `INTERACTION_DESIGN` | a 5,826-character constant in `shiploop_prompts.py` | prints nowhere (readings, section 1) |

### 1.2 Findings

**F1 (firm). The restraint half of the aim is written and it holds in builds.** Plan duty 8 asks for the lightest
channel per hop and the simplest placement. All eight designs chose request/response with a reason, and no run that
did not need one was given a socket, a queue or a broker (readings, section 2).

**F2 (firm). Message design has no home in what prints.** The printed text treats messaging as a channel choice and
tells the model to pick the lightest. Nothing printed says to name the messages, or that a state change belongs to
the message that causes it. The `messaging` concern row asks about "events, queues and notifications", and seven of
eight plans answered `no` with reasons such as "no messages or events" for products that send commands over HTTP.

**F3 (firm). The state-transition model exists only in the guide nobody opens.** Sequence flows, a state inventory
and a transition ledger are defined in `behavioral-requirements.md`. Real deliveries opened that file in 0 of 26 Sol
and 0 of 9 Sonnet runs (`docs/spec-elaboration-journal.md`). In the census no design has a list of states, a
transition table, or a record tying a message to the change it causes; none says what an acknowledgment means or
what happens to a late or repeated message.

**F4 (interim, one product). Small products come out right anyway; the multi-hop one does not.** In the seven small
builds the rules sit in one module the routes call. In the one multi-hop build (run H) 14 classes assign the status
field. Earlier journals record the same class of defect in built products: a second Enter decides the next proposal,
a reply stays pending for good after a storage failure, two processes confirm one order
(`docs/ratchet-vs-shiploop-journal.md`).

**F5 (firm). The spec's four passes ask for this thinking and for no record of it.** Spec duty 9 walks state
carriers, hops, arrivals against active state, and exits that cannot wedge, in 9,127 characters of prose. It names
no output, and none appears in the built specs.

**F6 (firm). Chains have no decision rule.** The printed criteria are freshness (for a channel) and volume (for a
companion service). Nothing says when to handle a consequence in the same call and when to emit a further message.

**F7 (firm). Observability: reuse is written, a default is not.** Discovery duty 11 asks for "event owners and sinks
to reuse" and the guide gives a reuse order ending in "a new facility only for a demonstrated unmet need". No text
says what to design when nothing exists. In the census no discovery recorded anything, seven of eight plans marked
the `observability` row `yes`, and what was built is a startup line and error text: no logger, no health check, no
request or correlation ID outside run H, whose request asked for them. One build silenced its access logs.

**F8 (firm). `INTERACTION_DESIGN` is a copy that does not ship.** It has grown from 3,095 to 5,826 characters since
the packet re-cut of 2026-10-11 while printing in no packet. Three tests pin it and the `rubric-eval` card offers it
as the symbol to compare, so a wording trial can be run on text that reaches no builder.

**What the history adds (readings, section 3).** Every measurement of this wording was taken on plans or specs,
never on products. A guide that is only named does not reach the product; on Sol the result template and refusals
arrive reliably and plan-stage prose in 6 of 12 sessions. Added text has displaced neighbouring text (channels cost
safeguards), and one added safeguard produced a Redis store nobody asked for. So the queue below asks for a table by
its exact shape, puts the behaviour at the spec stage, and is checked on products before it is released.

### 1.3 The change queue

Queued means written here with exact wording and an order. None of it is built. The wording goes into the duties,
which print; `INTERACTION_DESIGN` is not edited (H1).

**M1. Glossary: two terms** (`references/glossary.md`). The two definitions under "Terms used here" above.

**M2. Spec duty 9: give the passes an output.** After "the runtime quotas it meets.":

> For state that moves between named states, that more than one party can change, or that changes after the reply
> that started it, write under its R-<n> a table `Message | From -> To | In state | Guard | State after | Otherwise`:
> one row per message that changes it (a command asks for a change, an event reports one), where `Otherwise` says
> what the same message does in every other state or when it arrives twice or late (refused, ignored, or answered
> again from the stored outcome) and that nothing else changes. Other state: one line saying why it needs none.

**M3. Plan duty 8: the message list and the chain rule**, in place of the first sentence of its `channels` bullet:

> - messages and channels: under KNOWLEDGE/architecture.md ## Interfaces and boundaries write `### Messages`, one
>   row per message that crosses a boundary between parties (a person or client to a server, server to server, the
>   product to or from an outside API) or that a spec table names: `Message | Kind | From -> To | Channel | Causes
>   (R-<n>) | Reply or acknowledgment means | If repeated, late or lost`. Channel: per hop the lightest that meets
>   the stated freshness (in-process call; request/response; polling at a stated interval; email or platform
>   notification for changes hours apart; server-sent events, WebSockets or push only when seconds matter; a queue
>   or job only for a chain). Handle what a message leads to in the same call and transaction, unless the further
>   work can outlast or fail apart from the reply its sender waits for, more than one party reacts to it, its
>   receiver may be unavailable, or its changes have different owners and cannot commit together: then chain (emit a
>   further message that another handler takes up), name which of the four holds, carry one correlation ID from the
>   first message to the last, say what the person sees while it runs, and name its end states and who finishes a
>   chain that stops midway. A message needs no queue, broker or socket: most ride a call or a request.

The rest of the bullet (read state back after a push, cache only derived data, quota cost) stays.

**M4. `CODE_CRAFT` rule 8: one clause.**

> Change authoritative state in one place per entity: one handler per message (check the guard, apply, persist,
> then emit); routes, UI handlers, callbacks and jobs turn their input into that message and call it.

**M5. Step review focus (`IMPLEMENT_STEP_REVIEW_FOCUS_HEAD`): one condition.**

> - authoritative state changed outside its message's handler, a `### Messages` row this step builds with no
>   handler, or an `Otherwise` or `If repeated, late or lost` cell with no test;

**M6. Test-spec duty: cases from the tables.**

> For each spec transition row the step builds: a case for the change and one per `Otherwise` outcome. For each
> `### Messages` row it builds: a case that sends it twice.

**M7. The `messaging` concern row's question** (`shiploop_concerns.CONCERNS`): from "events, queues and
notifications" to "messages between parties, what carries each and the state change it causes". This changes what
`messaging: no` means against earlier runs, so it waits for the owner (D3).

**O1. Discovery duty 11: record what is in place, in an exact line**, in place of "observability: event owners and
sinks to reuse;":

> - observability in place: loggers, error reporters, metrics or tracing libraries and health checks in the
>   dependency and configuration files (variable names, never values), the runtime's own logs, and how an operator
>   reads each. Write under KNOWLEDGE/environment.md ## Platform facts one line: `Observability in place: <what,
>   with locators>` or `Observability in place: none found (checked: <what>)`;

**O2. Spec duty 6: an operability requirement.**

> A deliverable with a server, background work or a call to an outside service gets a non-functional requirement
> that a person running it can tell, from the product's own output, that it is up, which message failed, why, and
> for which request.

**O3. Plan duty 8: reuse, or a floor.** A new bullet:

> - observability: an AD-<n>. Reuse what environment.md's `Observability in place` line names, emitting through it
>   in its conventions. With none found, design this floor and no more: (1) one structured record per message
>   handled and per failure, to the runtime's own log output: message, correlation ID, entity, state before and
>   after, outcome with a reason code, duration; no secrets or personal data; (2) a correlation ID set at the first
>   hop, carried on every later message and shown with any error a person may report; (3) where the product is
>   deployed or runs unattended (a hosted target, a second process, background work), a health check that exercises
>   its real dependencies; (4) in KNOWLEDGE/environment.md, the command or page that reads each. Emit through one
>   module so an exporter (OpenTelemetry or the platform's own) can be attached there later; add no collector,
>   agent, dashboard, alerting service or paid dependency the request does not name. A product that runs only in
>   the person's browser or terminal shows its errors to the person and writes them to its console: one line.

**O4. Operations duty 2: read it back.**

> Read back one handled message's record by its correlation ID, and one health check result.

**H1. The unprinted constant.** Retire `INTERACTION_DESIGN` and point its three tests and the `rubric-eval` example
at the duties, as a change of its own (D4). Until then nothing in this queue is mirrored into it.

Size: about 3,800 characters across six packets, about 2,000 of them in the plan duty (21,257 today). The history
says added text displaces its neighbours, so the check reads the safeguards as well as the tables.

### 1.4 Order and the check before release

1. Build M1 to M6 and O1 to O4 as one candidate on a branch (text and tests), by an Opus worker. Run the fast suite.
2. Check on products before hardening. The decision it can change: release, move the tables into a result field
   with a structure gate, or drop.
   - Six sessions stopped at the plan stage on one multi-party case (the `hive` case), three on Sonnet medium and
     three on Sol medium. Read each by hand: is the spec table there, is `### Messages` there, does each row tie a
     message to its change; did a plan add a queue, a broker or a socket the request does not need; did the
     safeguards thin.
   - Only if both drivers write the tables: whole deliveries on that case, three a driver and arm, scored by product
     checks written first: a command sent twice has one effect; a command in the wrong state is refused and changes
     nothing; of two clients acting at once one is accepted; the count of places that write the state field; a
     failed request's correlation ID finds its record; the health check answers.
   - If Sonnet writes the tables and Sol does not: make `messages` a field of the plan result with a structure gate,
     its rows printed by the script into the item's later packets (the mechanism the concern rows use), and repeat.
3. A ShipLoop E2E round and its journal entry, then the release.

### 1.5 The owner's decisions

- D1. The stance itself: every interaction designed as named messages, a state change made only by the handler of
  the message that causes it, the channel still chosen by the ladder.
- D2. How far the observability floor goes. Queued as two rungs: records and a correlation ID for any server; a
  health check only where the product is deployed or runs unattended.
- D3. M7: whether the `messaging` row changes meaning.
- D4. H1: whether the unprinted constant is retired.

### 1.6 Not known

- Whether any of this changes a built product. No wording change to these definitions has been measured on
  products.
- How a multi-client browser product comes out today: no saved run of one was found.
- Whether "one handler per message" reads sensibly on a platform with its own handler model (Apex triggers, for
  one). The wording names no stack.
- Another session holds uncommitted edits to discovery duty 14 and spec duty 4 in the same file (worktree of branch
  `codex/shiploop-outcome-prompts`). They do not overlap this queue's lines, and that work is that session's.
