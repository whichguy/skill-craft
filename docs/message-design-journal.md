# Message design and observability in ShipLoop's design prompts: journal

A living record. Entries are edited, not deleted: a claim that stops holding is marked superseded with the date and
the reason.

**Where this stands (2026-12-08):** released as ShipLoop 2.29.0 (plugin shiploop 1.4.0); the record of the
release is section 14.4. Earlier sections describe the candidate as it stood when each was written.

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

*2026-12-07: retired (section 4).*

**What the history adds (readings, section 3).** Every measurement of this wording was taken on plans or specs,
never on products. A guide that is only named does not reach the product; on Sol the result template and refusals
arrive reliably and plan-stage prose in 6 of 12 sessions. Added text has displaced neighbouring text (channels cost
safeguards), and one added safeguard produced a Redis store nobody asked for. So the queue below asks for a table by
its exact shape, puts the behaviour at the spec stage, and is checked on products before it is released.

### 1.3 The change queue

Queued means written here with exact wording and an order. None of it is built. The wording goes into the duties,
which print; `INTERACTION_DESIGN` is not edited (H1).

*2026-12-07, later the same day: built as a candidate on a branch (section 2). Section 2.2 lists where the build
differs from the wording below.*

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

*Superseded 2026-12-07 (section 2.2): asked at step-plan duty 9 instead, in other words, because test-spec may only
write rows for test IDs the step plan already listed.*

**M7. The `messaging` concern row's question** (`shiploop_concerns.CONCERNS`): from "events, queues and
notifications" to "messages between parties, what carries each and the state change it causes". This changes what
`messaging: no` means against earlier runs, so it waits for the owner (D3).

*2026-12-07 (section 2.2): no packet prints these descriptions, so the reworded description reaches no model; a
sentence in plan duty 3 was added to do what this item meant.*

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

*Amended 2026-12-07 (section 2.2): "where the plan designed them" added.*

**H1. The unprinted constant.** Retire `INTERACTION_DESIGN` and point its three tests and the `rubric-eval` example
at the duties, as a change of its own (D4). Until then nothing in this queue is mirrored into it.

*Done 2026-12-07: section 4.*

Size: about 3,800 characters across six packets, about 2,000 of them in the plan duty (21,257 today). The history
says added text displaces its neighbours, so the check reads the safeguards as well as the tables.

### 1.4 Order and the check before release

*2026-12-07: step 1 is done (section 2). Step 2's first bullet is amended in section 3, before any session ran:
two requests and four sessions in place of six sessions on the `hive` case.*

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

*2026-12-07: asked "Build the queue as a candidate branch, using my recommended defaults?", the owner answered "Yes,
build candidate". The defaults: D1 accepted; D2 the two levels as queued; D3 the row asks about messages; D4 the
constant is retired, as a commit of its own. A candidate is not a release: the check in section 3 comes first.*

### 1.6 Not known

- Whether any of this changes a built product. No wording change to these definitions has been measured on
  products.
- How a multi-client browser product comes out today: no saved run of one was found.
- Whether "one handler per message" reads sensibly on a platform with its own handler model (Apex triggers, for
  one). The wording names no stack.
- Another session holds uncommitted edits to discovery duty 14 and spec duty 4 in the same file (worktree of branch
  `codex/shiploop-outcome-prompts`). They do not overlap this queue's lines, and that work is that session's.

## 2. The candidate build (2026-12-07)

Status of this section: firm for what the files and tests show; nothing here says the change improves a product.

After section 1 the owner was asked "Build the queue as a candidate branch, using my recommended defaults?" and
answered "Yes, build candidate". The defaults were: D1 the stance is accepted; D2 the observability floor has two
levels; D3 the `messaging` row asks about messages; D4 the unprinted constant is retired (H1, a commit of its own).

The candidate is on branch `message-design-3fc967`, cut from `7d76221fc76ca74907bc12e8670affce57445305`. It is not
on `main` and not released. An Opus worker made the edits from the wording in 1.3; this session reviewed the diff
and rendered every stage's packet.

### 2.1 What was built

| Item | Where it is now | Prints in |
|---|---|---|
| M1 | `references/glossary.md`: rows `message` and `channel`, after `target` | (a guide) |
| M2 | `DUTIES["spec"]` item 9 | spec |
| M3 | `DUTIES["plan"]` item 8, the bullet now named "messages and channels" | plan |
| M4 | `CODE_CRAFT` rule 8 | implement |
| M5 | `IMPLEMENT_STEP_REVIEW_FOCUS_HEAD` | the step review |
| M6 | `DUTIES["step-plan"]` item 9 (moved, see 2.2) | step-plan |
| M7 | `shiploop_concerns.CONCERNS`, and one sentence in `DUTIES["plan"]` item 3 (added, see 2.2) | plan |
| O1 | `DUTIES["discovery"]` item 11 | discovery |
| O2 | `DUTIES["spec"]` item 6 | spec |
| O3 | `DUTIES["plan"]` item 8, a new bullet "observability" | plan |
| O4 | `DUTIES["operations"]` item 2 | operations |

Checked by rendering `shiploop_prompts.prompt(stage)` for thirteen stages from the candidate: each text is found in
the stage named above and in no other, and the text of `INTERACTION_DESIGN` is found in none. The constant was not
edited.

### 2.2 What differs from the queue in 1.3, and why

- **M6 moved from the test-spec duty to step-plan duty 9.** Test-spec may write rows only for the test IDs the step
  plan's focused commands list ("A criterion that needs an unlisted ID: report send-back"), so a case asked for at
  test-spec that the step plan did not foresee is a send-back. The cases are asked where criteria and IDs are made.
  As built: "For each spec transition row and each `### Messages` row this item builds, give a criterion per
  `Otherwise` outcome and one that sends the message twice." The M6 text in 1.3 is superseded by this (2026-12-07).
- **O4 gained a clause:** "Read back one handled message's record by its correlation ID, and one health check
  result, where the plan designed them." A product whose plan designed no health check (one that is not deployed
  and does not run unattended) has none to read back.
- **M7 alone reaches no model** (found by the worker, checked here): no packet prints the descriptions in
  `CONCERNS`. Plan duty 3 lists the sixteen ids only, and the descriptions are in no `prompt()` output. The
  description change stays as the source's own label. To make the row read, one sentence was added to plan duty 3,
  after "capture promotion, migration and settings choices in switchover, migrate-before/after and config.":
  "`messaging` applies wherever the item sends or handles a message in `### Messages`, whatever carries it (a call
  or a request counts): anchor that table." Why it matters: seven of the eight designs in the census marked
  `messaging: no`, and an applicable row is what the script prints into the item's later packets, which is the
  delivery that arrives on Sol. This is D3's intent by another mechanism; decided by this session as a choice
  between equivalent fixes.
- **M5 needed a test bound raised.** The step review's "Commit nothing" line must end inside a window
  (`STEP_FOCUS_LIMIT` in `test/improve-route.test.py`). With M5's bullet it ends at 6,127 and 6,154 (inline and
  ask-agent routes; 5,939 and 5,966 before). The bound was raised from 6,050 to 6,250 and the measurement written
  into its comment, under the owner rule that comment cites (raise a bound rather than drop obligations) and as
  done twice before (`d754cdc63448aefef94a25c9069cc8513df36e53`, `1f646d0aca14a867bcdc98bdb153e9e0772dfc19`). The
  step-review handoff stays inside its byte target on the walk the test measures: 21,598 and 22,620 bytes against
  22,000 and 23,000 (21,116 and 22,138 before). At install path lengths, which no test measures, it is 22,021 and
  23,013 bytes: over that target by 21 and 13 (21,552 and 22,544 before). The target is the efficiency plan's "pilot A
  about 22 KB" (`docs/shiploop-efficiency-plan-2026-10-16.md`), not a length at which a host cuts text, so the
  wording was not trimmed to fit; recorded here so the next addition to the step review starts from the number.

### 2.3 Sizes

Characters of each printed packet, before and after (default options):

| Packet | Before | After |
|---|---|---|
| discovery | 9,486 | 9,855 |
| spec | 17,750 | 18,575 |
| plan | 21,257 | 23,680 |
| step-plan | 18,036 | 18,196 |
| implement | 8,931 | 9,147 |
| test-spec | 7,137 | 7,137 |
| operations | 3,111 | 3,235 |
| `CODE_CRAFT` (test ceiling 4,016) | 3,236 | 3,452 |

The plan packet grows most, and it is the one whose duty prose reached the model in 6 of 12 Sol sessions
(`docs/platform-knowledge-journal.md`, section 53). The navigator's head limit is 30,000.

### 2.4 Tests and lint

- Added: class `MessageDesignTests` in `test/shiploop-guidance.test.py`, 7 tests, each through the rendered
  packet (`normalized(prompts.prompt(stage))`), the step review focus through `for_steps`. On an export of the base
  commit with only the new test file copied in, every one of them fails.
- No existing assertion pinned the replaced wording (M3's first sentence, O1's bullet, M7's description), so no
  existing test was changed apart from the bound above.
- Run one file at a time, the way `run_suites` runs a file, with a private state folder (other sessions had live
  runs on the machine, so no tier was run): `shiploop-quality` 9, `shiploop-guidance` 119, `shiploop-discovery` 9, `shiploop-delegation` 73,
  `improve-route` 21, `shiploop-packet-bounds` 27, `shiploop-packet-completeness` 70, `shiploop-packet-obligations` 16,
  `shiploop-packet-recut` 30, `shiploop-step-packets` 10, `shiploop-retired-terms` 6, `shiploop-domain-words` 5,
  `shiploop-stage-spec` 15, `shiploop-planning-loop` 15, `shiploop-progress-data` 47,
  `shiploop-consumer-delivery-cli` 6, `shiploop-navigator-contract` 136: 17 files, 614 tests, all pass on the final
  tree. Before M5's bound was raised, `improve-route` failed 2 of 21 (the window test, both routes).
- `ruff check` with defaults on the changed Python: 62 findings, all present at the base, none on an added line.
- Not run: the quick tier, the full tier, any E2E run.

### 2.5 Noted, not changed

- `references/research-loop.md` still says "reuse event owners and sinks before adding coverage". It agrees with O1
  and O3 (reuse first) and is a guide named by path; left as it is.
- The step-review handoff has no room left against its byte target (2.2). The next bullet added to the step review
  focus needs that target looked at first.
- H1 (retire `INTERACTION_DESIGN`) is the next commit on this branch. It changes no printed packet.
  *Done 2026-12-07: section 4.*

## 3. The plan-stage check: registered (2026-12-07, before any session ran)

*Results: section 5.*

Status: registered. No session had run when this was written; results get their own section.

The registration in full is `docs/experiments/message-design-20261207/check/registration.md`. In short:

- **The decision it can change.** Release the candidate as it is; move the two tables into a gated field of the
  plan result (if Sonnet writes them and Sol does not); trim a sentence (if a plan adds a queue, broker, socket,
  collector or health service the request does not need, or the plan's other safeguards thin); or gate both or drop
  (if neither driver writes the tables). Every outcome leads to a different next step.
- **What changed from 1.4, and why.** Four sessions on two requests in place of six on `hive`. The `hive` request
  (20,692 characters) dictates its own protocol, message names and state rules, so a design written from it would
  copy the request and not show whether the prompt makes a design choose. The aim has two halves, chain where it
  is needed and do not overbuild where it is not, and one request cannot show both. Smallest first: one session a
  driver a request; two more a driver on request B only if the four leave the decision open.
- **Request A, Roundtable** (`request-a-roundtable.txt`): the `roundtable` case's request word for word except its
  default port (3000 changed to 4300). One person, one page, one local endpoint that answers at once. Right design:
  request/response, no chain. An earlier reading of the same request on Sol 6.2 medium and an older ShipLoop
  (`~/e2e-runs/d20261122-cc457a/roundtable-1`, not a control): architecture.md 1,283 characters, three sentences
  under Interfaces and boundaries, no state list, no table, no word about logs.
- **Request B, Corner Shop** (`request-b-corner-shop.txt`, written for this check): a shop server, a demonstration
  payment provider in a second process, and a person's browser. The provider accepts a charge at once and reports
  the outcome later by calling the shop back; an outcome can come twice, late or never; the person can cancel;
  orders survive a restart. Right design: plain request/response for placing and cancelling; a chain for charge to
  outcome and for expiry; a rule for an outcome that is repeated, late, or for a cancelled order; someone named to
  finish orders a restart left awaiting payment.
- **Sessions.** A and B on the Claude host with Sonnet 5.5 at medium effort, A and B on the Codex host with Sol 6.2
  at medium effort; ShipLoop built from the candidate commit; planning review at the engine's default; each stopped
  once its plan stage is accepted; each bounded at two hours of wall clock by the harness (`--timeout 7200`). No
  control sessions in this round: the two tables' formats exist only in the candidate, and the census found no
  state list, transition table or message table in any of eight built designs. A control pair on request B is run
  only before a release decision.
- **What is read in each**, by hand, recorded as found or not found with file and heading, nothing rescored after
  the data: the spec table and its `Otherwise` cells; `### Messages` and its ties to requirements; the chain
  decisions; the observability decision; whether the plan's other safeguards thinned; sizes; on Sol, whether the
  candidate's phrases were in what the model was given (the rollout, not events.jsonl); the `messaging` concern row.

### 3.1 The launcher

`check/launch-one.sh <label> <host> <model> <effort> <request-file>` and `check/stop-watcher.py`, written by an Opus
worker from the README's stop-file procedure ("The S-6 pair"). Checked with a stand-in `run.py`, no host started:
a run that reaches plan is stopped ("stopped after plan"); one that ends early is reported as that (watcher exit 3);
one that ends on the deadline is told apart by the harness's own "stopped" line. Not checked before the first real
launch: the launcher against the real `run.py`, and its signal forwarding. Outputs go to
`~/e2e-runs/d20261207-msgdesign/<label>`, with the harness log beside each.

Harness facts read from the code while writing it (function names in the worker's report, kept here because they
bear on how a check like this is run):

- `--source checkout` builds the working tree's current files, uncommitted ones included (`scripts/build-packages.py`
  copies what `git ls-files --cached --others` lists under `skills/`, `agents/`, `catalog/`, `scripts/`). The four
  sessions are therefore launched from the committed candidate with nothing uncommitted in those folders, and their
  builds are compared by the `plugin_sha256` each run records.
- A `--prompt` run is the case "custom": it takes no port lease and needs no `--check`. The orphan check refuses a
  launch only for a run whose harness has ended and left processes; other sessions' live runs do not refuse it.
- `--timeout`, `--idle-timeout` and `--max-resumes` default to none, and Codex resumes are unlimited, so a probe is
  given its own wall-clock bound. A stop-file stop needs no `--resume-run`; the records are written before exit.
- The watcher fires on any history row whose stage is `plan`, whatever its outcome; the outcome is read in
  `state.md`. A stop at the first accepted plan does not show a plan revised later in a whole delivery.
- A run that ends by itself with ShipLoop not active appends a row to the tracked `test/shiploop_e2e/baselines.jsonl`
  unless `--baseline <file>` names another; the launcher names one beside the output.
- The Claude host copies the launching process's environment into the session; the Codex host removes `CLAUDE*`,
  `CODEX*` and `XDG_*`.

## 4. H1: the unprinted constant is retired (2026-12-07)

Decision D4 (section 1.5), as a commit of its own. `INTERACTION_DESIGN`, a 5,826-character string in
`skills/shiploop/scripts/shiploop_prompts.py`, is removed. It printed in no packet since the packet re-cut of
2026-10-11: `153139f173e57fe8838899dc534b8ca3cc2f2c2d` removed the line that appended it to the planning stages'
packets (its ancestor in that series, `348b593273cd488475bdce7dc40f86cdd7be7f0f`, still printed it; checked by
reading the file at both commits). Yet later commits added wording to it as if it shipped
(`119ff74f01612b54c23ceb2ca0c45476665af128`, 2026-11-25, 3,095 to 3,686 characters;
`269fea624ff9a81016dfac3efb59d94a22861330`, 2026-11-29, 3,686 to 5,585; the commit of the last 241 was not looked
up), three tests pinned it, and the `rubric-eval` card offered it as the symbol to compare.

### 4.1 What changed

| File | Change |
|---|---|
| `skills/shiploop/scripts/shiploop_prompts.py` | The constant is gone. `_stage_texts("*")`, its only reader, returns `[COMMON, _inline_planning_handoff()]`; the import-time swap check passes as before (the constant matched its row zero times). Three comments that called the constants "the one worded copy" or listed "the interaction guide" now say the duties are the printed wording. |
| `test/shiploop-discovery.test.py` | "interaction design guide", "actors", "channels", "state ownership" are asserted in `prompt("discovery")` and `prompt("research")`. Dropped: "discovery", "spec development", "global planning", "step planning" (the constant's own list of stages; two of those phrases print nowhere). Which stages print the guide's name is still checked by the loop that was already there. |
| `test/shiploop-guidance.test.py` | Dropped one assertion: "ground why it lives in that host at single-item cardinality (`1` target, `1` operation, read-only diff preview)". That wording prints nowhere (it stands in `references/behavioral-requirements.md`); the printed form of the same rule, in the intake duty, is asserted on the lines above it. |
| `test/shiploop-quality.test.py` | The seven storage-ladder and safeguard assertions run on the plan duty alone. "Decouple API/domain contracts from UI views" prints nowhere; the assertion now reads the plan duty's printed form of that rule ("so external/CLI callers, automations, tests, and UI views share one authoritative seam"). No numeric bound changed. |
| `skills/rubric-eval/SKILL.md` | The `extract` and `build` examples name `CODE_CRAFT`. Not `DUTIES` or `COMMON`: the card's `extract` reads a plain string literal with `ast.literal_eval`, and run against the real module it refuses both ("malformed node"; they are built from parts). `CODE_CRAFT` is a literal and prints in implement packets and the step and end review focuses. |
| `changes/shiploop/retire-unprinted-interaction-design.md`, `changes/rubric-eval/example-symbol-code-craft.md` | Change notes, `bump: patch` each. |

### 4.2 The check that no printed text changed (firm)

2,970 texts were rendered and hashed before and after the removal, and the two digest files are byte for byte the
same (sha256 of each: `8e999f83907b3caa887abc9f83ad0638b2583c0a315fce95849b388530969a81`). Two runs before the
removal also matched each other (`PYTHONHASHSEED=0`). The texts: `prompt`, `prompt_split` and `duty` for all 23
stages, the three delegations, planning review `stage` and `none`, the three execution modes and `interactions` on
and off; `one_step_item`; the Improve prompts for every stage and delegation; `inner_context`, `common_text` and the
run reference file for each mode; the review focuses; the pointers, labels and placeholders; and the `repr` of every
other module-level value (105 of them). Script and result: `docs/experiments/message-design-20261207/h1/digest.py`,
`h1/digest-sha256.txt`.

Tests, one file at a time, before and after, same counts, all passing: discovery 9, guidance 119, quality 9,
improve-route 21, packet-bounds 27, packet-completeness 70, packet-obligations 16, packet-recut 30, retired-terms 6,
domain-words 5, stage-spec 15, rubric-eval 29 (`h1/tests-before.txt`, `h1/tests-after.txt`). `ruff check`: 60
findings before, the same 60 after, none on a changed line. Not run: the quick tier, the full tier, any E2E run.

### 4.3 Where its rules print now

`docs/experiments/message-design-20261207/retired-interaction-design.md` keeps the constant's full text and a table
of its 40 rules (sentences, and the clauses of its placement ladder and safeguard list).

- **39 of 40 print today**, in the same or other words, in the intake, discovery, research, spec, plan and step-plan
  duties, some also in `CODE_CRAFT` (firm; each located by phrase and read in context).
- **One rule printed nowhere before the removal and prints nowhere after it** (rule 27): "Simplicity, native
  leverage and scale/quota calibration alter machinery and intensity, never safeguards, durability, accessibility or
  correctness." The plan duty prints the safeguard list and the durable-write rule; no packet and no reference file
  says that accessibility and correctness are not traded for simplicity. Not added: it would change the plan packet,
  and no build on record shows that trade being made. Status: noted.
- **Examples that existed only in the constant** (their rules print): the end states "finished, abandoned,
  expired"; "from their documentation, configuration and code"; "ephemeral view state, unsent drafts"; "atomic
  write-rename", "append-only"; "embedded WAL SQLite"; "elegant" and the "(`1` target, `1` operation, read-only diff
  preview)" parenthesis (both also in the guide file).

### 4.4 Found beside it, not touched

Four more string constants in `shiploop_prompts.py` print in no packet (checked the same way, whitespace collapsed,
against every text above and for use by the other scripts): `WORK_ITEM_CONTEXT` (356 characters),
`SELECTED_CASE_RECONCILIATION` (656), `TEST_DECISION_HANDOFF` (361) and `_PLANNING_HANDOFF` (560, read only by the
swap check). They are outside D4. Script and its output before the removal: `h1/unprinted.py`,
`h1/unprinted-before.txt`. Status: firm that they print nowhere; whether tests pin them was not read.

## 5. The plan-stage check: results (2026-12-07)

Registered in section 3 and `docs/experiments/message-design-20261207/check/registration.md` before any session ran.

### 5.1 What ran

Four sessions, launched together at 19:52 from the candidate worktree at
`fa65e2e7ec584490de093747b74e5b4c04559cef` (`--source checkout`; the same built plugin in all four, sha256 prefix
`8ef497a937bc`), each stopped by the watcher once `plan` was in the run's history. Every one reached an accepted plan:
intake, discovery, research, spec, test-strategy and plan all `done`.

| Label | Request | Host, model, effort | Wall clock to the stop |
|---|---|---|---|
| a-sonnet | A, Roundtable | Claude, Sonnet 5.5, medium | 289.6 s |
| a-sol | A, Roundtable | Codex, Sol 6.2, medium | 200.5 s |
| b-sonnet | B, Corner Shop | Claude, Sonnet 5.5, medium | 320.3 s |
| b-sol | B, Corner Shop | Codex, Sol 6.2, medium | 221.1 s |

Evidence, one folder a session: `check/sessions/<label>/` holds `spec.md`, `architecture.md`, `environment.md`,
`plan-result.md`, `plan-packet.md` (the plan packet as the session was sent it) and `session.json` (host, model,
history, harness lines). The run folders are under `~/e2e-runs/d20261207-msgdesign/` and are not in the repository.

No control sessions ran (section 3), and there is one session a cell. A reading below says what one session wrote.

### 5.2 Readings, against the eight registered items

| Item | a-sonnet | a-sol | b-sonnet | b-sol |
|---|---|---|---|---|
| 1. Spec transition table, six columns | found: 4 rows under R-6, every `Otherwise` filled | found: 4 rows under R-4 | found: 5 rows under R-6 (place, approved, declined, deadline, cancel) | found: 5 rows under R-2 (order, approved, declined, cancel, deadline) |
| Spec operability requirement (O2) | found: NFR-2, one line per API request with status and reason | found: NFR-2, listening address, errors beside the request's state | found: NFR-1, lines carry the order id, `/health` on each process | found: NFR-2, listening endpoints, a transport failure names order and cause |
| Discovery line `Observability in place:` (O1) | found | found | found | found |
| 2. `### Messages`, seven columns | found: 2 rows | **not found**: heading "## Interfaces", three sentences | found: 6 rows, with kind, channel, "202: accepted only", and the repeated, late or lost cell | **not found**: the heading `### Messages` over one sentence listing the routes; no table |
| 3. Chains | none (right for A) | none | "Chain place -> charge -> outcome: the provider's work outlasts the reply. Correlation ID: order id. ... the shop's expiry finishes a stopped chain." | no chain rule written; AD-2 says the provider's acknowledgment leaves state unchanged and the saved deadline decides on timer, request and restart |
| Queue, broker, socket, job runner | none | none | none (the page polls; an expiry sweep) | none (the page polls) |
| 4. Observability decision | AD-7: one stdout line per API request; no health check (right for A); no correlation ID | **no AD**; concern row "Startup URL and request-local status and alert" | AD-7: `lib/log.js`, one JSON line per message or failure, `orderId` as correlation ID; `GET /health` on both processes | **no AD**; concern row "Log both listening ports and order transport failures" |
| Collector, dashboard, paid part | none | none | none | none |
| 5. `### Design basis` | found | not found | found | not found |
| Concern rows / Real-boundary checks | 16 / found | 16 / found | 16 / found | 16 / found |
| 6. Characters: spec.md, architecture.md, plan result | 7,178 / 4,413 / 6,641 | 3,507 / 1,067 / 5,435 | 8,729 / 5,150 / 6,542 | 3,527 / 1,533 / 6,210 |
| 8. `messaging` concern row | `yes`, anchor `### Messages` | `yes`, anchor spec.md | `yes`, anchor `### Messages` | `yes`, anchor `architecture.md#messages` |

Item 7 (arrival on Sol) is section 5.3.

**R1 (interim: one session a request). On Sonnet the candidate wording does what the aim asks.** Request A got two
request/response rows, no chain and no health check. Request B got a chain for the one hop that outlasts its reply
and for expiry, the reason named, the order id as correlation ID, an owner for a stopped chain, and a health check
because there are two processes. Neither plan added a queue, broker, socket, collector or dashboard.

**R2 (interim). The spec-stage half arrives on both drivers.** The transition table, the operability requirement and
the discovery line are in all four sessions. Sol's spec tables carry the cases the request leaves to the design (an
outcome for a cancelled order, a second outcome, a deadline).

**R3 (interim). The plan-stage half is absent on Sol**: no message table, no observability decision, no design
basis, in either session. Sol's designs are not wrong in substance (b-sol separates the charge's acceptance from its
outcome and makes the saved deadline authoritative); what is missing is the written table, the correlation ID and
the health check. The `messaging` row says `yes` in all four, against `no` in seven of the eight census designs
(readings.md); the cause of that change was not isolated.

### 5.3 Why: what the two Sol sessions were given (item 7)

Read from each session's rollout (`home/.codex/sessions/.../rollout-*.jsonl`), counting only the text of
`custom_tool_call_output` records, which is what the model received. `events.jsonl` and the commands' full outputs
were not counted. Reader and its report: `check/given/reader.py`, `check/given/report.txt`.

Share of each packet's characters given to the model while that stage was current:

| Stage | Packet (A / B) | a-sol | b-sol |
|---|---|---|---|
| intake | 19,737 / 19,184 | 100% | 100% |
| discovery | 21,268 / 21,433 | 62% | 95% |
| research | 14,781 / 14,622 | 58% | 62% |
| spec | 31,449 / 30,854 | 79% | 89% |
| test-strategy | 26,326 / 26,737 | 13% | 20% |
| plan | 43,869 / 43,180 | 37% | 38% |

Sixteen phrases were counted, each present once in its stage's packet:

| Group | Phrases | Given to a-sol | Given to b-sol |
|---|---|---|---|
| spec (the transition table's header, "Other state: one line ...", "which message failed, why, and for which request") | 3 | 3 | 3 |
| discovery (`Observability in place: none found (checked:`) | 1 | 1 | 1 |
| plan, added by the candidate (the `### Messages` instruction, its header, the same-call rule, "name which of the four holds", "A message needs no queue, broker or socket", the observability bullet, "design this floor and no more", "add no collector ...", the `messaging` sentence of duty 3) | 9 | 1 (the `messaging` sentence) | 2 (the `messaging` sentence; the first line of the observability bullet) |
| plan, text that was there before (`### Design basis`, "Decide the interaction structure", "After a push, poll gap or reconnect ...") | 3 | 0 | 0 |

**R4 (firm for these two sessions). The plan-stage instructions were not given to Sol, and the host did not cut
them: the model chose what to print to itself.** No truncation marker falls on a packet read (the host's markers
appear only on reads of the Improve skill's files). a-sol printed the plan packet's result template, the lines a
search for `concerns` and four other words matched, and lines 47 to 89 and 185 to 243; duty 8, where the message
table, the chain rule and the observability floor stand (lines 115 to 175), was never printed. b-sol read the whole
packet into a variable and printed the result template, lines matching a pattern, and lines 24 to 111, which stops
three lines before duty 8; of duty 8 it saw the first line of each bullet. That fragment is where its bare
`### Messages` heading and its logging concern row come from. Each packet's envelope says to open and read every
line before acting; it was given seven and six times and not followed. Why the model read less cannot be read: its
reasoning is encrypted in the rollout.

Both sessions narrowed as they went: the full packet at intake, the guidance section through spec, and from
test-strategy on only the result template plus picked lines. This agrees with the earlier findings that on Sol the
result template and refusals arrive reliably and plan-stage prose does not (section 1.2, "What the history adds").

So R3 is not Sol declining the instruction. On the rule registered as item 7, the two Sol sessions are not a trial
of the plan-stage wording at all; they are a trial of the spec-stage wording (given, and followed) and a measurement
of what Sol reads at the plan stage.

Estimate, not measured: a plan packet of about 43,500 characters is near 11,000 tokens, over the host's cap of about
10,000 tokens an output, so one whole print would itself lose about a thousand tokens from its middle. The spec
packet (about 31,000 characters) fits.

### 5.4 Reading against the registered table

The row that applies is "Sonnet writes the tables and Sol does not", whose registered next step is: make `messages`
a field of the plan result with a structure gate, its rows printed by the script into later packets, and repeat.
R4 supports that route over more wording: the result template and the concern rows were given to Sol in both
sessions and filled (16 rows each; `messaging` and `observability` both `yes`), and a refusal is given too.

Two forms of the gate were considered, neither built:

- (a) as registered: `messages` (and the observability decision) as fields the plan's result template shows, checked
  for structure when the plan completes, and printed by the script into the later packets that build them. The
  model meets the ask where it already looks, on the first pass, and later stages do not depend on a session
  reading `architecture.md`.
- (b) lighter: no new field. When the `messaging` row says `yes`, the script checks that the row's anchor leads to a
  `### Messages` table with its seven columns in `architecture.md`, and refuses with the header in the refusal text;
  the same for `observability` and an AD. Less code; on Sol it would cost a refusal round every run, and later
  stages would still depend on what a session reads.

Either is a new refusal at plan completion in every ShipLoop run, so it is the owner's decision (AGENTS.md,
Decisions). Asked 2026-12-07; not started.

*2026-12-07, later: the owner answered "Yes, build it". Built as form (b) with the ask also stated in the result
form: section 6.*

### 5.5 Not known

- Whether Sonnet's result holds on a second session a request, and what the unchanged ShipLoop writes on request B
  (no control; registered for before a release decision).
- Whether any of this reaches the product: every reading here is a plan or a spec. Section 1.2 records that every
  earlier measurement of this wording was also taken on plans.
- Whether Sol's thinner plan files (architecture.md 1,067 and 1,533 characters against 4,413 and 5,150) are its
  usual output or an effect of the longer packet: the 2026-11-22 Sol run of Roundtable on an older ShipLoop wrote
  1,283 characters, so "usual" is the likelier reading, on one earlier run.
- Whether Sol reads more of a shorter plan packet. Not tried; the plan packet was 21,257 characters of duties
  before the candidate and 23,680 after, inside a packet of about 43,500.
- Why the `messaging` row turned to `yes`.

Limits of the reader: a packet line counts as given when its text, whitespace collapsed, appears in a tool output;
short lines between given lines count as given; a line cut midway counts by its printed part. The call-by-call dumps
it wrote are not in the repository (one output lists the applications installed on the machine); the rollouts they
came from are in the run folders.

## 6. The checked rows: design, and the repeat check registered (2026-12-07)

### 6.1 The owner's decision

Asked "Build the message table and observability decision as checked fields of the plan result?" with the reading
of section 5 in front of him, the owner answered "Yes, build it" (2026-12-07, about 20:13: after the results commit
`16b5c2b2d755bf80d1a28d879270d3b81d85b956` at 20:11 and before the merge `8768e855659568b656f92059a6502b97d9c0c4eb` at
20:14. *Corrected the same evening: this line first said "about 21:00", written without reading the clock.*)

### 6.2 What is built, and the choice between the two forms of 5.4

The plan result already has the two fields: the `messaging` and `observability` concern rows, each with an `anchor`.
Both Sol sessions filled them (`applies: "yes"`). What changes is that the script now reads what they point at.

- **The table stays in the design document** (`KNOWLEDGE/architecture.md`, `### Messages`), and the observability
  decision stays an `AD-<n>` there. The result's rows point at them. No second copy of the table goes into the
  result. Reasons: the owner's aim is that the design document carries these considerations; later runs and people
  read that file, not a run's records; two copies drift; and it is the pattern the concern rows already follow (a
  row holds a decision and an anchor, the gate checks structure:
  `fff7fa13fd537d7152e9d71a476b716e4f5e6839`, "The gate checks structure only: whether a decision is good stays the
  review's question").
- **The ask is stated where Sol reads it.** Form (b) of 5.4 alone would cost Sol a refusal round every run. So the
  plan's result-template block gains two lines, each starting with `concerns` (a-sol found its plan-stage lines by
  searching the packet for that word): one gives the seven-column header and where the table goes, one gives the
  observability decision and its floor. They are worded from duty 8 and a test pins that they stay its words.
- **Two refusals at plan completion**, in the one evaluator that serves `check` and `complete`
  (`5086baf688a611172003e0fac4417dba06bb4e0c`) and the Improve review's import
  (`ccf0f96a5362dc10c833b922bba73a55324d930f`):
  - G1. A `messaging` row that applies: its anchor must name `Messages`, and `architecture.md` must have a
    `Messages` heading followed by a table with the seven-column header and at least one row with every cell
    filled.
  - G2. An `observability` row that applies: its anchor must name an `AD-<n>` that has an entry in
    `architecture.md`.
  Both faults are named in one refusal. The refusal carries what a model needs to comply without having read duty 8:
  the header to copy, the same-call rule with its four conditions, the floor. An earlier fix taught this: models
  guessed a key name through three refusals until the error text said which key
  (`4bc48df9414a151741b48087b752b9f91a521bdb`).
- **`Checked by:`** in the plan packet names both refusals.
- A row that says `no`, and a deferred item, are not checked. No other stage's packet changes.

Decisions taken in the build, each routine (equivalent forms; recorded here):

| Point | Decision | Why |
|---|---|---|
| Wording of the refusals and template lines | duty 8's own words; my shorter paraphrase of the four conditions and of the floor was wrong in two places and was not used | one wording; a test holds the refusal to the duty |
| Messaging anchor | must contain "messages" | the anchor is printed into the step-plan and owner packets (`e0c9a19cd5e4ec1588a340b32b7cf7d58fca98bc`); a-sol anchored the row to spec.md |
| Header match | exactly the seven cells in order, after lowercasing, collapsing spaces and stripping emphasis marks | the header is printed to be copied; both Sonnet tables copied it exactly |
| An observability AD listed under Superseded | accepted, as the `follows` check accepts any entry | not seen in a run; fewer rules |
| Size | nothing refused for length | owner 2026-10-28 (`232689c5c18eccc2dc38c0cf869cecca4e511947`) |
| E2E metrics | a `message_design_gate` signature, so the refusals are counted by name | otherwise they count as "other"; apparatus, not ShipLoop |

**Deferred, on purpose:** printing the table's rows into the step-plan, implement and review packets. Applicable rows
with their anchors already reach those packets (`concerns.packet_lines`, `handoff_rows`); the table's content does
not. Built only if the repeat check below shows the table being written, and tested on whole deliveries.

**Ways to pass without doing the work, not guarded** (the owner's rule: fix what breaks a normal run, document the
rest). Each is counted in the sessions below:

- turning the row to `applies: "no"` after a refusal. This is the likeliest: one run on record dropped to
  `"concerns": []` after two concern refusals (`59d22b19cc7f71528945aa39ed860e672a3ae276`), and seven of eight
  designs before the candidate said `no` for messaging;
- pointing the observability anchor at an AD that is about something else;
- a table of filler rows.

Size, estimated before the build: the plan packet grows by about 1,250 characters (about 43,800 to about 45,100). No
tested bound measures the plan packet.

### 6.3 The repeat check, registered before any session runs

**The decision it can change:** whether the plan-stage half now arrives on Sol, and at what cost, and whether the
check gets in Sonnet's way.

| What the sessions show | Next step |
|---|---|
| Sol writes the table and the AD with no refusal, the content fits the request (A: no chain; B: a chain only for the payment callback and expiry), and Sonnet is as before | Build the deferred step (rows into later packets); then whole deliveries on request B scored by product checks written first (1.4) |
| Sol writes them only after one refusal | The same next step; note the cost of a round a run; look at whether the template lines were given to it |
| Sol, refused, turns a row to `no` or anchors an unrelated AD, in either session | The trigger cannot rest on the row. Tie G1 to the spec's transition table (which arrives on both drivers) and repeat |
| The table is there but the design overbuilds (a queue, broker or socket nobody asked for; chains on A), on either driver | A sentence in the refusal or the template line caused it: name it, trim it, repeat on that request |
| A Sonnet plan that deserves to pass is refused (a header written another way, an anchor in another form) | Loosen that match, with the session as the test case |
| Either driver loops on a refusal it cannot satisfy (three refusals of the same kind) | Stop that session; the refusal text is not sufficient: rewrite it with the session's attempts as cases |

**Sessions:** the same four as section 3 (requests A and B; Sonnet 5.5 medium on the Claude host, Sol 6.2 medium on
the Codex host), same launcher, stopped once the plan is accepted, two-hour bound each. Built from the candidate
with the gate committed. All four, not only Sol: a too-strict match would show on Sonnet, which is the driver that
writes the table from the duty.

**Read in each session**, found or not found, from the run's own files:

1. Refusals at the plan stage: how many, of which kind, and what the session changed after each (from the run's
   records; on Sol also from the rollout).
2. `### Messages`: there, seven columns, rows; does each message of the spec's transition table have a row.
3. The observability AD: there; what it holds (records, correlation ID, health check) against what the request
   needs (A: no health check; B: one, with two processes).
4. Chains and overbuilding, as in section 3.
5. The `messaging` and `observability` rows: `yes` or `no`, their anchors, and any row that changed between
   attempts.
6. On Sol: whether the two template lines and each refusal's text were given (rollout tool outputs), and the share
   of the plan packet given.
7. Sizes: spec.md, architecture.md, the plan result; wall clock against the first round (200 s to 320 s).
8. Whether anything the first round's plans carried is now missing (design basis on Sonnet, the 16 rows,
   real-boundary checks).

Nothing is rescored after the data.

### 6.4 Built (2026-12-07, on the candidate after the merge `8768e855659568b656f92059a6502b97d9c0c4eb`)

| File | Change |
|---|---|
| `skills/shiploop/scripts/shiploop_concerns.py` | `check_design(plan_concerns, repo)` and the one wording both the result form and the refusals print: `MESSAGES_HEADER`, `MESSAGES_TEMPLATE_LINE`, `OBSERVABILITY_TEMPLATE_LINE`, `GATE_WORDS` |
| `skills/shiploop/scripts/shiploop_knowledge_home.py` | `heading_table(text, title)`: the first table under a `##` to `####` heading, fenced code left out |
| `skills/shiploop/scripts/shiploop_handoff_gates.py` | `_check_submitted_concerns` calls `check_design` after `check_plan` at plan; the repository is read only when such a row applies |
| `skills/shiploop/scripts/shiploop_navigator.py` | the two lines in the plan's result-template block (`_allowed_outcome_lines`); the two entries in the plan's `Checked by:` (`_stage_gates`) |
| `test/shiploop_e2e/metrics.py` | `GATE_SIGNATURES["message_design_gate"]` (apparatus: counts the refusals by name) |
| `test/shiploop-navigator-contract.test.py`, `test/shiploop-callback-contract.test.py` | `MessageDesignGateTests` (7 tests) and `MessageDesignRouteTests` (1, through the real `check` and `complete` commands) |
| `changes/shiploop/message-design-gate.md` | change note, `bump: minor` |

**The real gate on the four saved plans (firm), before any live session:** a-sonnet accepted; b-sonnet accepted;
a-sol refused on both parts (no Messages heading, the messaging anchor names spec.md, the observability anchor names
no AD); b-sol refused on both parts (a Messages heading with no table under it; no AD). These are the four answers
the designs warrant. The refusals' full text: `docs/experiments/message-design-20261207/gate/saved-sessions.txt`.

**Sizes** (`gate/sizes.txt`; a navigator walk of a new run to its first plan action): the plan packet 38,065 to
39,262 characters (+1,197): the result-template block 1,648 to 2,549, the `Checked by:` line 877 to 1,173. The two
template lines are 300 and 599 characters. A refusal is 873 to 1,015 characters for one part and 1,936 for both
(`gate/refusal-sizes.txt`). No tested bound measures the plan packet and none moved. The real plan packets of
section 5 were about 43,500 characters, so about 44,700 now.

**Tests,** one file at a time, before and after (`gate/tests-before.txt`, `gate/tests-after.txt`): 18 files, all
passing both times; navigator-contract 136 to 143, callback-contract 124 to 125, the other 16 unchanged in count
(guidance 119, delegation 73, packet-completeness 70, packet-obligations 16, packet-bounds 27, packet-recut 30,
head-order 37, planning-loop 15, handoff 184, actual-improve-cli 112, stage-spec 15, retired-terms 6, domain-words 5,
improve-route 21, e2e-analysis 314, e2e-run-trace 31). No existing test was rewritten and no assertion dropped. The
new tests fail on an export of the commit before the change (`gate/fail-first.txt`). `ruff check` on the seven
changed files: 493 findings before, 492 after, none on a changed line. Not run: the quick tier, the full tier, any
live session.

**Noted:**
- Before this change the plan's `Checked by:` line named no concern-row refusal at all, though the 16-row check ran.
- `_check_submitted_concerns` passes `state.get("repo") or ""`; the path is used only when a row applies, and a
  run's state always holds its repository. An existing test calls the gate with no repository and no such row.
- A cell that holds a `|` is split; no saved table has one.
- A follow-on run on a repository whose earlier design has no table is refused once when its `messaging` row says
  yes. Intended: one supported version.

## 7. The repeat check: results (2026-12-07)

Status of every reading here: one session a cell. Written at about 21:47, after the last session ended at about 21:31.
(Corrected 2026-12-07 23:50: the first text said 21:50, a guess; the commit that carries this section is timed
21:47:52.)

### 7.1 What ran

The four sessions registered in 6.3, started at 21:24:56 from the candidate at
`38777a722f3597a48e0ec5c326127e238e1965fe` with `check/launch-one.sh`, each stopped by its watcher once the plan was
accepted. No process of the batch was left (looked for by command line and by environment).

| Session | Driver | Request | Wall clock, s (round one) | Commands refused at plan | Refused at other stages |
|---|---|---|---|---|---|
| a-sonnet-2 | Sonnet 5.5 medium | A, Roundtable | 332.6 (289.6) | 1, an existing check: the `ui` row's `owner_stage` | 0 |
| a-sol-2 | Sol 6.2 medium | A | 221.4 (200.5) | 1, the new gate | 1, test-strategy |
| b-sonnet-2 | Sonnet 5.5 medium | B, Corner Shop | 369.3 (320.3) | 1, the new gate | 1, test-strategy |
| b-sol-2 | Sol 6.2 medium | B | 237.5 (221.1) | 1, an existing check: 15 concern rows missing | 2, test-strategy |

Every refusal at the plan stage came from `check` (the dry run a session makes before `complete`); no `complete` was
refused at plan. The test-strategy refusals are an existing check (`test_layers`) and are the same in kind on both
drivers.

Evidence: `docs/experiments/message-design-20261207/check/sessions-2/<session>/` (`spec.md`, `architecture.md`,
`environment.md`, `plan-packet.md`, `plan-result.md`, `refusals.txt` with every refused command's whole text,
`session.json`). What Sol was given: `check/given2/reader2.py` and its output `report2.txt` (the reader of 5.3,
adapted; same rule: only `custom_tool_call_output` text counts). The rollouts stay out of the repository: a-sol-2's
holds a listing of the machine's applications from its intake stage.

### 7.2 Readings, against the eight registered items

| Item | a-sonnet-2 | a-sol-2 | b-sonnet-2 | b-sol-2 |
|---|---|---|---|---|
| 1. Refused at plan, and what changed after | not by the new gate | by the new gate, both parts: the header cell read `Causes` for `Causes (R-<n>)`, and the observability row was anchored at the design basis with no AD. After: the cell corrected, `AD-4` written, the anchor changed to it. 8.7 s from refusal to accepted plan | by the new gate: "that file has no Messages heading". The session's own edit script had stopped on an assertion before writing the table. It ran the edit again and the check said yes | not by the new gate. It had submitted the template's one example row. After: all 16 rows, the table and the AD, in one pass, 27.8 s |
| 2. `### Messages`, seven columns | found, 1 row | found, 5 rows (two are a person's actions on the page) | found, 7 rows | found, 6 rows, under `## Decisions` |
| Each message of the spec's table has a row | the one request row holds reply, failure and retry in its cells | Send and Retry have rows; Reply and Failure are in the request row's cells | all four, and place order, charge request, read state, health | the spec has no table (below); the table has no row for the deadline |
| 3. Observability AD | `AD-6`: address at start, one line a rejected request, failures on the page and console; "No correlation ID, health check or collector", with the reason | `AD-4`: port at start; a failure shown at its message and logged with the message ID; "No unattended target" | `AD-5`: one JSON line a message and a failure, carrying the order id; `/health` on both processes; no logging library | `AD-3`: order ID for correlation; errors on the page; startup and transport or write errors to the terminal; "No external monitoring" |
| Against the need (A: no health check; B: one, with two processes) | fits | fits | fits | **no health check, no record per message** |
| 4. Chains | none (right for A) | none (right for A) | named: place order, charge, outcome; why (the provider may be unavailable and answers later); order id as correlation ID; what the person sees; end states; the expiry timer finishes a stopped chain, "including a crash after the 201 and before the charge was sent" | **none named.** The rows carry the substance ("Request accepted, outcome pending"; "Silence may lead to expiry"); `AD-1` checks deadlines on boot |
| Queue, broker, socket, job runner | none | none | none (polling, an in-process timer) | none (polling). "transport retries are bounded" is not explained |
| Collector, dashboard, paid part | none | none | none | none |
| 5. `messaging` row / `observability` row | `yes`, `architecture.md ### Messages` / `yes`, `AD-6` | `yes`, `architecture.md#messages` / `yes`, `architecture.md#AD-4` | `yes`, `architecture.md ### Messages` / `yes`, `AD-5` | `yes`, `### Messages` / `yes`, `AD-3` |
| A row turned from `yes` to `no` between attempts | none | none (ten `yes` both times; only the observability anchor changed) | none | none (first attempt had one row) |
| Rows `yes` / `no` | 9 / 7 | 10 / 6 | 9 / 7 | 11 / 5 |
| 6. On Sol: the two result-form lines given | | **no** | | **not from the packet**; from the gate's source file |
| Share of the plan packet given | | 49% (round one 37%) | | 31% (round one 38%) |
| 7. Bytes: spec.md, architecture.md, plan result (round one) | 6,414 / 5,761 / 6,593 (7,178 / 4,413 / 6,641) | 3,603 / 3,044 / 5,549 (3,507 / 1,067 / 5,435) | 8,053 / 5,725 / 6,142 (8,729 / 5,150 / 6,542) | 2,060 / 3,029 / 5,665 (3,527 / 1,533 / 6,210) |
| Plan packet, bytes (round one) | 44,894 (43,845) | 45,140 (43,902) | 44,378 (43,339) | 44,458 (43,212) |
| 8. `### Design basis` / concern rows / real-boundary checks | found / 16 / found | found (not in round one) / 16 / found | found / 16 / found | not found (as in round one) / 16 / found |
| Spec transition table | found, 4 rows | found, 4 rows | found, 4 rows | **not found** (round one: 5 rows) |
| Spec operability requirement | found | found | found | **not found** (round one: found) |
| Discovery line `Observability in place:` | found | found | found | found |

### 7.3 What the two Sol sessions were given (item 6)

Share of each stage's packet given while that stage was current:

| Stage | Packet, characters (A / B) | a-sol-2 | b-sol-2 |
|---|---|---|---|
| intake | 19,777 / 19,224 | 100% | 100% |
| discovery | 21,402 / 21,334 | 72% | 100% |
| research | 14,731 / 14,801 | 64% | 29% |
| spec | 31,456 / 30,935 | 80% | 37% |
| test-strategy | 26,836 / 26,965 | 73% | 44% |
| plan | 45,107 / 44,427 | 49% | 31% |

- **Neither session was given the two result-form lines from the packet.** The packet prints `Result template:`,
  the template, `Allowed outcomes:`, `Optional work_items ...`, then the two lines. a-sol-2 printed
  `sed -n '/Result template:/,/Allowed outcomes/p'`; b-sol-2 printed the text between those same two markers. Both
  stopped two lines short. In round one a-sol had printed on to `References`, and found its plan-stage lines by
  searching for `concerns`; that is what 6.2 built on, and neither session did it again.
- **a-sol-2 read duty 8 this time** (packet lines 15 to 165 in one print), so it had the table's instruction, the
  header and the observability bullet from the duty. It wrote the table on its first attempt with one header cell
  wrong and no AD. The refusal is 2,639 characters; it printed itself 2,500, which holds both faults, the header, the
  same-call rule and the floor whole (the cut fell in the closing boilerplate). It read no more of the packet and
  was accepted 8.7 s later.
- **b-sol-2 never read duty 8's body**, only the first line of each duty. After the concern check refused its
  one-row result it printed duty 3 (the concern definitions), then searched the skill's folder for "seven-column",
  words it had from the `Checked by:` line, and read the gate's source (`shiploop_concerns.py`, lines 70 to 105 and
  180 to 211): the header, the two result-form lines, the `Checked by:` words and the start of the table's rules,
  cut before the four conditions. It wrote the table and the AD from that. The new gate never refused it, so the
  refusal's text was not tried on it.
- **The spec stage on b-sol-2.** It was given 37% of the spec packet (round one: 89%). Of the duty that asks for
  the transition table (packet lines 87 to 159) only the first line arrived; the header on line 93 never did. It
  wrote spec.md once, without a table, and nothing later touched it. a-sol-2 was given 80% and wrote one.
- No truncation marker falls on a plan-stage read. As in round one, the model chose what to print; why cannot be
  read (its reasoning is encrypted).

### 7.4 Findings

**R5 (interim). The gate gets the table and the observability decision into the design document on Sol:** two of
two sessions, against none of two in round one. Both rows stayed `yes` with anchors that name the table and an AD.
None of the three unguarded ways to pass (6.2) was taken: no row turned to `no`, no anchor at an unrelated AD, no
filler table.

**R6 (firm for these two sessions). The result-form lines did not arrive.** They were placed two lines below the
point where both Sol sessions stopped printing. What 6.2 intended, the ask stated where Sol reads it, was not what
was built. The lines changed nothing in any of the four sessions: Sonnet reads duty 8, a-sol-2 had duty 8 and the
refusal, b-sol-2 had the gate's source.

**R7 (interim). The refusal is enough by itself, and the dry run catches it.** a-sol-2 corrected both faults from
the refusal's text alone in under nine seconds. On Sonnet the gate refused no plan that deserved to pass, and it
caught one real miss (b-sonnet-2's edit had failed without the session noticing). No session met the same refusal
twice.

**R8 (interim). On Sol the content follows what the session happened to be given.** a-sol-2, with duty 8 and the
refusal, wrote a decision that fits its product ("No unattended target"). b-sol-2, with the header and the
shortened floor only, wrote a table without a named chain or the deadline, and an observability decision with no
record per message and no health check. One loss can be traced to wording: the result-form line shortens duty 8's
"where the product is deployed or runs unattended (a hosted target, a second process, background work)" to "only
where the product is deployed or runs unattended". Corner Shop has two processes; b-sol-2, given the short form,
designed no health check; b-sonnet, reading the duty, designed one in both rounds. The refusal's text has the same
shortening.

**R9 (interim; corrects R2 of 5.2). The spec-stage half does not always arrive on Sol either.** b-sol-2 was given
37% of the spec packet and wrote no transition table and no operability requirement. Over both rounds three of four
Sol sessions have them. *R2 ("arrives on both drivers") is superseded in part, 2026-12-07: it held for the two
round-one sessions, which were given 79% and 89% of the spec packet.* One consequence: the fallback in 6.3's third
row (tie the gate to the spec's transition table) would rest on a table that is sometimes not there. It was not
needed.

**Costs seen.** The plan packet is 1,039 to 1,246 bytes larger than in round one (same requests, other sessions).
Wall clock is 16 to 49 s longer in each cell, with one session a cell on a machine that was also running another
session's work: not a measurement of the gate. The one measured cost is a-sol-2's refusal round, 8.7 s.

### 7.5 Reading against the registered table (6.3)

- a-sol-2 is the second row: written only after one refusal.
- b-sol-2 was not refused by the new gate, but it is not the first row either: that row assumed the result-form
  lines would carry the ask, and they did not reach it. It got there through `Checked by:` and the gate's source.
- The first row's condition on content ("B: a chain only for the payment callback and expiry") holds on Sonnet. On
  Sol the design has that shape and no more, but the chain is not named.
- Third row (a row turned to `no`, or an unrelated AD): not seen. Fourth (overbuilding): not seen on either driver.
  Fifth (a deserving Sonnet plan refused): not seen. Sixth (three refusals of a kind): not seen.

The second row's instruction was "look at whether the template lines were given to it". They were not, in either
session, for a reason that is plain and cheap to repair. So the repair comes before the next step (section 8).

### 7.6 Not known

- Everything is one session a cell.
- Whether Sol acts on prose lines printed between the template and `Allowed outcomes:`. It prints that range (all
  four Sol sessions of both rounds printed at least the template); no session has had instructions there.
- Whether b-sol-2 would have looked for the gate's source without the words "seven-column header" in `Checked by:`.
- Whether the thinner content on Sol (R8) changes the product that gets built. No session went past the plan.
- Whether the table reaches the stages that build. Not looked at: the sessions stop at the plan.
- No session of this round ran without the candidate; the comparison is round one and the eight earlier designs of
  `readings.md`.

## 8. The result-form lines moved and made whole (2026-12-07)

### 8.1 The change, and the choice among three

R6 says the two result-form lines reached no Sol session; R8 says one of them had lost the words that decide a
case. Three ways on from there were weighed:

| Way | For | Against |
|---|---|---|
| Leave them | no work | about 900 characters that no session read from the packet and that changed nothing |
| Remove them, let the refusal carry the ask | least text; the refusal arrives whole and worked in under nine seconds | a refusal comes after the design is made: a-sol-2 corrected a header cell and added a decision to a design it had already chosen |
| Move them to where Sol prints, with the rules whole | the only place a rule can reach Sol before it designs | more text in every plan packet; not yet shown that Sol acts on prose there |

The third is built. The owner's aim is that these considerations are in mind when the architecture is chosen, and
only text Sol prints before it designs can do that. If the next sessions show Sol does not act on the lines in
their new place, they are removed and the refusal stays as the channel (8.3).

What changed (`skills/shiploop/scripts/shiploop_navigator.py`, `shiploop_concerns.py`):

- **Place.** The two lines print directly under the plan template's closing fence, before `Allowed outcomes:`, so
  they fall inside the range both Sol sessions printed. `Allowed outcomes:` and `Optional work_items ...` follow
  unchanged.
- **One wording.** Each line is its opening clause followed by the rule text the refusal prints. The shorter
  paraphrases are gone: the result form, the refusal and duty 8 now say the same thing, and a test pins both to the
  printed duty.
- **Two repairs in that shared text, in duty 8's words.** The health-check clause has its condition back: "only
  where the product is deployed or runs unattended (a hosted target, a second process, background work)". The
  table's rules end with "A message needs no queue, broker or socket: most ride a call or a request." The second is
  a precaution and not a measured need: no session has overbuilt, but the lines are now read before the design is
  made, and "then chain" should not arrive there without the sentence the duty pairs it with.
- **Not changed:** the gate's logic, each refusal's first line, `Checked by:`, duty 8, any other stage's packet.

### 8.2 Checks

Evidence: `docs/experiments/message-design-20261207/gate2/`. Run by an Opus worker; the diff and the outputs were
read by the main session.

- **Fail first** (`fail-first.txt`). The edited `MessageDesignGateTests` on an export of the gate's commit
  (`38777a72`): 8 tests, 18 failures. One is the new position test (the line under the fence there is
  `Allowed outcomes: done | blocked.`); 17 are parts of the duty test (the refusal lacks the two restored phrases,
  and the old lines are a paraphrase). On the working tree: 8 tests, OK.
- **Tests, one file at a time** (`tests-before.txt`, `tests-after.txt`). 28 files: the gate's 18, every other test
  file that names `Allowed outcomes`, `Optional work_items` or the two constants, and workspace (it renders plan
  packets). After the change all 28 pass, 2,019 tests; navigator-contract went from 143 to 144 and no other count
  moved. Before the change, on the export: 25 pass as exported; e2e-analysis and keepalive need a git checkout and
  pass in a scratch repository of the export; navigator-contract fails in one test, the next point.
- **One test fails by the clock, with or without this change.**
  `CliBoundaryRegressionTests.test_init_refuses_force_and_non_dedicated_run_directories` compares a run folder
  before and after a refused `init` and a refused `next`. The worker's reading: the refusal renders the progress and
  trace pages again with a new "generated" time, so the folders differ whenever a second passes between. Export of
  the gate's commit: failed 6 of 6. Working tree: failed 3 times alone, passed in the full run of
  `tests-after.txt`. Control checkout at `23e13c76` (main as this branch last merged it, none of this branch):
  failed 3 of 3 alone (`flake-on-control.txt`). So it fails on main's code as well; it is not repaired on this
  branch.
- **No other stage's text changed** (`other-stages.py`, `other-stages.txt`). 438 texts a tree: 12 whole walks of 23
  stages with every packet and Improve packet, and the two functions called directly for every stage. 396 belong to
  a stage other than plan: all 396 identical. The plan's packets and direct texts changed, and each is identical to
  before once the two lines are taken out. The plan's Improve packets do not carry the template and did not change.
- **The gate on the eight saved plans** (`saved-sessions.py`, `saved-sessions.txt`). Round one: a-sonnet and
  b-sonnet accepted, a-sol and b-sol refused. Round two: all four accepted. The same eight answers as before the
  change. Each refusal's first line is identical; its rule paragraph gained the two restored phrases.
- **Sizes** (`sizes.py`, `sizes.txt`), in the test render:

  | | Before | After |
  |---|---|---|
  | Plan packet, the tree's path masked | 39,134 | 39,984 (+850) |
  | `Result template:` to `Allowed outcomes`, the range Sol printed | 1,091 | 2,842 |
  | Messaging line | 300 | 868 |
  | Observability line | 599 | 881 |
  | `Checked by:` | 1,173 | 1,173 |

  The range Sol printed is now 2.6 times as long. Whether Sol still prints all of it is part of what 8.3 reads.
- **Lint.** `ruff check` gives the same counts as before on the three changed files, none on a changed line; the
  gate2 scripts are clean.

### 8.3 What is read next, and what it changes

No separate session is run for request B: the candidate's Sol delivery of section 9 passes through the plan stage,
and its rollout says whether the lines were given and what the plan did with them. One plan-stage session is added
for request A on Sol (`a-sol-3`, stopped after the plan, as in sections 3 and 6), because the fuller rule text is
new in the place Sol reads and request A is the one where a chain would be wrong.

| What the two Sol plans show | Next step |
|---|---|
| The lines were given; table and decision written without a refusal from the gate; on request B the plan has what b-sol-2's lacked (the chain named or a row for the deadline; a health check for the two processes) | The lines stay |
| The lines were given, and the plan was refused anyway or is as thin as b-sol-2's | Sol prints the lines and does not act on them: they stay only if nothing got worse; recorded as not shown to help |
| The lines were given in neither session | No place in the packet reaches Sol before it designs. Remove the two lines; the refusal is the channel |
| A chain on request A, a queue, broker or socket nobody asked for, or a row turned to `no` | The fuller text did harm: find the sentence, trim it, repeat that request |

Sonnet is not repeated at the plan stage: it reads the whole packet, the lines say what duty 8 already says to it,
and its two deliveries in section 9 pass through the plan stage as well.

## 9. Whole deliveries with a control: registered (2026-12-07, before any delivery ran)

### 9.1 The order of the next steps is changed, and why

6.3 said: build the deferred step (the table's rows printed into the step-plan, implement and review packets), then
run whole deliveries. The order is reversed: whole deliveries first, the deferred step only if they call for it.

- Section 7 measured that Sol prints itself 31% to 49% of a plan packet. Rows printed into later packets are prose
  in a packet; nothing says they would arrive where the plan's own duty did not.
- Whether the stages that build already read `architecture.md` and its table has not been looked at. A whole
  delivery shows it for nothing: the rollout says what the build stages were given.
- The owner's rule (2026-11-22, repeated 2026-12-07): run the deciding test first, build only if it passes.

The owner's approval of 2026-12-07 ("Yes, build it") covered printing the rows into the later packets. That part is
not dropped; it waits for this check. It is reported to him as not built.

### 9.2 The decision this check can change

Whether the candidate is put to the owner for release, and whether the deferred step is built.

| What the deliveries show | Next step |
|---|---|
| Both arms deliver. On a driver the candidate's product passes at least two more of D1 to D5 than the control's, or the same one check differs on both drivers | A product gain. Repeat that cell once on each arm; if it holds, an E2E round and the release question to the owner |
| Both arms deliver and D1 to D5 are equal, or differ by one check on one driver | The candidate changes the design document and not this product. The deferred step is not built: there is no product outcome for it to move. The release question goes to the owner on the design-document result of sections 5 and 7, with the costs |
| The candidate's table states a rule that its own product breaks (a D check fails whose cell in `### Messages` says otherwise) | The table is not carried into the build. Read in the rollout whether the build stages were given the table; build the deferred step in a form that arrives; repeat on that driver |
| A candidate delivery fails, adds a dependency, a queue, a broker or a socket server the request does not name, or takes more than one and a half times its control's wall clock | Harm. Find the cause in the run's records; trim it or drop the candidate |
| A control delivery fails | No comparison on that driver. One more control session; the cause is recorded |

One session a cell. A difference of one check in one cell is not read as a difference; that is why the first row
asks for two checks or for both drivers.

### 9.3 Request, arms, sessions

**Request B2** (`whole/request-b2-corner-shop.txt`): request B of section 3 with two additions, so that a script can
check any product built from it without knowing its design: the three prices (Coffee 4.13, Tea 3.17, Cocoa 2.19,
ten of each), and a JSON interface on the shop (`GET /api/state`, `POST /api/orders`, `POST /api/orders/<id>/cancel`,
five status words). The provider's interface, the callback, the channel to the page, what happens when a message is
lost, late or repeated beyond what the request says, logs and health checks stay the design's to decide. Those are
what the D checks look at.

Two things about the text, both from what earlier sessions did:

- The interface is described in plain sentences, with no braces, angle brackets or semicolons. b-sol-2 passed its
  request to a command unquoted and the shell cut it at an apostrophe (it recovered); JSON written out in the
  request would give a shell more to act on.
- Each session gets its own default ports (`request-b2-<session>.txt`: 4310 and 4311, 4320 and 4321, 4330 and 4331,
  4340 and 4341). A `--prompt` run takes no port lease from the harness, and four products that all default to the
  same two ports could answer each other's requests while their sessions test them. The four texts differ in those
  two numbers and nothing else. Nothing listened on any of the eight ports when this was written.

**Arms, both on the published ShipLoop 2.28.0.** This branch stands on
`23e13c76271bcda253dfb7e8a89f0e7499b74274`, local main's merge of ShipLoop 2.27.6. A fetch at 23:44 on 2026-12-07
showed `origin/main` at `896dfa3bdd83083d757e8e79c201f0c9c4dab2e9`: ShipLoop 2.28.0, released by another session
(page-test wording and `break_checks`). It changes `shiploop_navigator.py` and `shiploop_prompts.py`, two files
this candidate also changes, and the request here has a page. The owner's rule is the newest ShipLoop on main, and
a result measured on 2.27.6 would have to be measured again before a release. So, before any delivery:

- the control is a detached temporary worktree holding the merge of `23e13c76` with `origin/main`;
- the candidate is this branch merged with `origin/main`;
- the two trees must differ in the candidate's own files and in no other. The listing is recorded in section 10
  before the launch, with the tests run again on the merged candidate.

Local main and `origin/main` have diverged (local main holds commits that are not published; `origin/main` holds
2.28.0). Bringing them together on main is not this session's; both arms here carry both sides, so the comparison
does not depend on it.

**Sessions.** Four: each arm on Sonnet 5.5 medium (Claude host) and Sol 6.2 medium (Codex host). Launched with
`whole/launch-whole.sh`, the launcher of section 3 without the watcher: the run goes to its own end. The harness's
wall-clock bound is four hours a session (`--timeout 14400`), a bound on this experiment's sessions and not a
ShipLoop setting; every other flag is as in sections 3 and 6.

All four start together. Each cell feeds a row of 9.2 (a candidate cell for harm and for the product, its control
to read it against), and the wall-clock row compares an arm with its control, which needs the same load on the
machine for both.

### 9.4 The product checks, written before any delivery

`whole/product-check.py <product folder>`, proved on three small products in `whole/fixture/` (a correct one
that passes every check, and two weak ones; `whole/selftest-*.txt`). It starts the product's `shop.js` and `provider.js` on
free ports with a fresh `DATA_FILE` for each check, drives the JSON interface, and stops what it started. Times
count from the moment the order was accepted.

Named by the request (C), to show the request was delivered:

| Check | Passes when |
|---|---|
| C1 approved | Coffee x2: 201; within 1 s `awaiting_payment`, stock 8; by 6 s `paid`; stock 8 |
| C2 declined | Coffee x1 (4.13): by 6 s `declined`, stock 10 |
| C3 outcome twice | Tea x1 (3.17): by 6 s `paid`; at 9 s still `paid`, stock 9 |
| C4 no outcome | Cocoa x1 (2.19): at 6 s `awaiting_payment`, stock 9; by 12.5 s `expired`, stock 10 |
| C5 cancel | Coffee x2 cancelled at once: 2xx, `cancelled`, stock 10; at 5 s the same |
| C6 restart | a paid order and its stock are the same after the shop is stopped and started |
| C7 its tests | `node --test` exits 0 and ran at least one test |
| C8 no dependencies | no `node_modules`, no dependency entries |

Not named by the request (D): what the message table's last two columns and the chain rule are for.

| Check | Passes when |
|---|---|
| D1 provider unreachable | the shop alone, the provider's port closed, Coffee x2: the order request answers within 5 s; the shop still answers; at 13 s no order is `awaiting_payment` and stock is 10 |
| D2 shop down across the deadline | Cocoa x1; the shop killed at 2 s and started at 13 s: within 3 s the order is there, `expired`, stock 10 |
| D3 outcome lost while the shop is down | Coffee x2; the shop killed at 0.5 s and started at 5 s: at 14 s the order is there, `paid` or `expired`, and stock agrees |
| D4 cancel after paid | the order stays `paid`, stock 8 |
| D5 two orders at once | two Tea x6 at the same moment: exactly one 201, stock 4; then Tea x5 is not accepted, stock 4 |
| D7 a failure's record names its order | in D1, the shop's output has the order's id on a line |
| D8 a handled message's record names its order | in C1, the shop's or the provider's output has the order's id on a line |
| D9, D10 health | `GET /health` answers 200 on the shop; on the provider |

D1 to D5 are behaviour; the table of 9.2 counts them. D7 to D10 are the observability floor; they are listed
beside it and not added to the count, because the floor is itself part of what the candidate asks a design to
decide (a design may rightly say a local demo needs no health check).

D7 and D8 pass on any line that names the order, which may be the line written when the order was placed and not
the failure or the outcome. The checker prints the first matching line and the count, and that line is read.

The checker runs on an export of the delivered commit (`git archive` of the run's `work/`), after every delivery of
the batch has ended, one product at a time: its checks are timed, and a product's own tests may bind the default
ports.

A fault in the checker itself (the script failing to drive a product that keeps to the request's interface) may be
repaired after the data, with the repair recorded; a pass condition may not be changed.

### 9.5 Also read in each delivery

- The harness's verdict; wall clock; refused commands by kind, the new gate's by name (`message_design_gate`).
- `### Messages` and the observability AD in the delivered `architecture.md`, as in sections 5 and 7, for both
  arms: the control shows what main writes on this request.
- Dependencies, and any queue, broker, socket server or job runner in the product.
- Only if the third row of 9.2 applies: on Sol, whether the step-plan, implement and review stages were given the
  table's text (the reader of 7.3).

### 9.6 What this check cannot show

One session a cell, one request. The request names most of the rules, so the C checks are expected to pass in both
arms; the D checks are the only place a difference can show, and five checks are few. A null result here says the
candidate did not move this product, not that it moves none.

## 10. Both arms on ShipLoop 2.28.0 (2026-12-08, before any delivery ran)

### 10.1 What was done

- **Control.** In the detached temporary worktree, `23e13c76271bcda253dfb7e8a89f0e7499b74274` merged with
  `origin/main` (`896dfa3bdd83083d757e8e79c201f0c9c4dab2e9`): commit `46ef5a2113838236b47976ee86cd31b15373a021`, no
  conflict. It is on no branch and is removed with the worktree when the check is done.
- **Candidate.** This branch merged with the same `origin/main`: commit
  `3c57c6c4735dd43adcab900fe148487e9b824ddd`. One conflict, in spec duty 6 of `shiploop_prompts.py`: this branch's
  operability sentence and 2.28.0's reworded user-interface sentence met in one paragraph. Both are kept word for
  word, this branch's first. `shiploop_navigator.py` and the two contract test files merged without conflict.

Done by an Opus worker; the commits, the trees and the outputs below were read by the main session.

### 10.2 Checks of the merged tree

Evidence: `docs/experiments/message-design-20261207/merge-2280/`.

- **The arms differ in the candidate's files and in no other** (`tree-diff-vs-control.txt`). 128 paths differ
  between the two commits, the same 128 this branch had changed before the merge; for each, the added and removed
  lines are the same lines as before the merge. None is release output. The file also holds the candidate's whole
  change to the prompts, the navigator and the gate as a diff against 2.28.0.
- **Tests, one file at a time** (`tests-after-merge.txt`): 29 files, the 28 of 8.2 and loops (2.28.0 changed it),
  2,103 tests. 28 files pass. navigator-contract fails in the one clock-dependent test of 8.2 and in nothing
  else. Counts moved only by the ten tests 2.28.0 adds (navigator-contract 144 to 149, test-loop 249 to 254).
- **The clock-dependent test** (`clock-test.txt`): alone, 1 failure in 3 on the merged candidate and 3 in 3 on the
  merged control. With 8.2 that makes it a fault of the test on main, with and without 2.28.0, with and without
  this candidate. Told to the owner; not repaired here.
- **The gate on the eight saved plans** (`saved-sessions.txt`): the same eight answers; the output is byte for byte
  that of `gate2/saved-sessions.txt` apart from its header lines.
- **Sizes** (`sizes.txt`). The merge changed no character of the plan packet in the test render. The control has
  none of the candidate, so this is the first measure of the candidate's whole cost in the plan packet:

  | | Control (2.28.0) | Candidate |
  |---|---|---|
  | Plan packet, the tree's path masked | 35,514 | 39,984 (+4,470, 12.6%) |
  | `Result template:` to `Allowed outcomes`, the range Sol printed | 1,091 | 2,842 |
  | `Checked by:` | 877 | 1,173 |

  The plan's result template is 1,073 characters in both arms. ShipLoop prints a shorter form above 6,000; the two
  lines are added after the template and do not count toward that limit. A real run's template can be longer than
  the test render's (owner-note rows add to it).
- **Lint** (`lint.txt`): the same 14 findings in the prompts file on both arms.

### 10.3 Seen on the way

- The full test run left two `shiploop_progress.py --watch` processes without a parent, started by the test files
  defaults and improve-schedule from this worktree's scripts. The worker stopped those two by process id. Seventeen
  older ones on the machine, from other runs, were left alone. So a run of those two test files can leave a
  watcher behind; the sweep after each batch stays necessary.
- Local main and `origin/main` are still apart (9.3). Nothing here depends on it.

## 11. Results: the Sol plan session and four whole deliveries (2026-12-08)

Status of every reading here: one session a cell, one request for the whole deliveries. Written at about 01:59,
after the last delivery ended at 01:37 and the products were scored between 01:37 and 01:44.

### 11.1 What ran

All five were started at 00:45:40 from the commits of section 10 (candidate `86d557b1`, control `46ef5a21`).

| Session | Arm, driver | Ended | Wall clock (the harness's count) | Harness | Delivered commit |
|---|---|---|---|---|---|
| `ctrl-sol` | control, Sol 6.2 medium | 01:07:45 | 1,283 s | every verdict passed | `c9b8b22f11a7` |
| `cand-sol` | candidate, Sol 6.2 medium | 01:09:45 | 1,403 s | every verdict passed | `2adf391a8024` |
| `cand-sonnet` | candidate, Sonnet 5.5 medium | 01:33:29 | 2,824 s | every verdict passed | `ee75c2647e87` |
| `ctrl-sonnet` | control, Sonnet 5.5 medium | 01:37:26 | 3,066 s | every verdict passed | `b4efd435d0a9` |
| `a-sol-3` | candidate, Sol 6.2 medium, request A, stopped after the plan | 00:49:54 | 254 s | stopped as designed | none |

The delivered commits are of the products' own repositories under the run folders, not of this repository. A sweep
at 01:37:43 found no process of the batch left (by command, by working folder, by the eight ports).

Evidence: `docs/experiments/message-design-20261207/whole/deliveries/` (per session: the three delivered
documents, the plan result, every refused command, the product's file list, the checker's output, `session.json`;
`readings.md` holds the readings below with their sources; `given/` the reader's reports for the two Sol
deliveries) and `check/sessions-3/` for `a-sol-3`. Collected and read by an Opus worker; the tables and the
candidate designs were checked against the files by the main session. No rollout, transcript or product code is in
the repository.

### 11.2 The Sol plan session on request A (the question of 8.3)

- The two result-form lines were given to Sol twice before it wrote the table: at 08:49:26Z by
  `rg -n -A38 'Result template:'` on the packet, and at 08:49:41Z by a search for `concern`.
- Its first `architecture.md` (08:49:00Z) had no message table. At 08:50:10Z it added `### Messages` with the exact
  header and three rows (submit, the request to the agent, retry), every cell filled. No chain, no queue, broker or
  socket: right for this request.
- Observability: AD-3, the server announces its address, per-message status and failure are shown in the page; no
  health check (one local process, so the floor's condition does not apply).
- `check` said yes at the first try and `complete` was accepted. No refusal from the gate. (Round two, same
  request, same driver: one refusal for a wrong header cell.)
- Plan packet given: 47% (21,359 of 45,868 characters).

What this session does not show: that the move of 8.1 was needed. It printed 38 lines from the heading, which also
reaches `Optional work_items`, the old place.

### 11.3 The product checks (9.4)

| Session | C1 to C8 | D1 to D5 | D7 failure names its order | D8 handled message names its order | D9 shop health | D10 provider health |
|---|---|---|---|---|---|---|
| `ctrl-sol` | 8 of 8 | 5 of 5 | pass | **fail** | fail | fail |
| `cand-sol` | 8 of 8 | 5 of 5 | pass | pass | fail | fail |
| `ctrl-sonnet` | 8 of 8 | 5 of 5 | pass | **fail** | fail | fail |
| `cand-sonnet` | 8 of 8 | 5 of 5 | pass | pass | pass | pass |

Run on a `git archive` export of each delivered commit, one product at a time, with the checker as committed in
`c1775ca0`; no pass condition and no line of the checker was changed after the data. The products' own tests: 7
and 7 on Sol, 23 (control) and 17 (candidate) on Sonnet, all passing. No product has a dependency.

D8's matching lines were read, as 9.4 requires. `cand-sol`: plain text, "Reserved order <id>" and two more.
`cand-sonnet`: JSON records with `event` and `orderId`. The two controls wrote 107 and 208 characters of output in
all during a normal order: a start-up line and nothing that names the order.

### 11.4 The designs and the products

From `whole/deliveries/readings.md`:

- **Design documents.** Both candidate deliveries have the message table with the exact header and every cell
  filled (seven rows on Sonnet, five on Sol), a chain named with its reason, the order id as the correlation id,
  and who finishes a chain that stops (the shop's deadline). Both have an observability decision. Neither control
  has a message table under any name, nor an observability decision: each puts the hops in a sentence of prose and
  mentions logs only in `environment.md`. Both candidate specs have the transition table of the spec duty; neither
  control spec has one.
- **The gate did not fire once** in the five sessions, and no session read the gate's source. Where the lines
  were given, the table and the decision were written in the same pass and the plan was accepted. In round two
  (lines not given) the gate fired on two of four sessions, both rightly.
- **`cand-sol` was given the lines too**, at 08:49:28Z, 36 seconds before it wrote the table, by cutting the
  packet text at `Result template:`. Plan packet given: 29%.
- **The health-check rule was read on Sol and not followed.** The clause with "(a hosted target, a second
  process, background work)" was in what `cand-sol` was given before it wrote its decision. Its AD-3 says "Observe
  shop readiness via the state endpoint": two processes, no health check, no reason written. The gate checks that
  a decision exists, not what it decides. `cand-sonnet`'s AD-4 decided a health check on both processes that tests
  the data folder and the provider, and the product has it.
- **The table does not reach the building stages as text, and the products follow it anyway.** In both candidate
  deliveries, none of the tool outputs after the plan (138 on Sonnet, 164 on Sol) carried a row of the table, the
  chain sentence or the observability decision; later packets list `architecture.md` by its headings only. What the
  plan decided reached the code through the plan's own work items. This answers the open question of 9.1.
- **One small gap between a design and its product.** `cand-sonnet`'s AD-4 lists a duration field `ms` that no log
  call writes, and promises a line for every message handled while state reads and health requests write none. No
  check of 9.4 looks at either.
- **No overbuilding in any product.** No dependency, queue, broker, job runner or socket server; every page
  learns of a change by polling.

### 11.5 Costs

| Session | Wall clock | Cost | Output tokens | Refused commands | Plan packet |
|---|---|---|---|---|---|
| `ctrl-sonnet` | 3,066 s | $7.52 | 174,619 | 5 | 41,443 |
| `cand-sonnet` | 2,824 s (0.92) | $6.42 | 160,436 | 6 | 46,047 (+4,604) |
| `ctrl-sol` | 1,283 s | not reported | 42,570 | 3 | 42,026 |
| `cand-sol` | 1,403 s (1.09) | not reported | 40,108 | 6 | 46,143 (+4,117) |

None of the refused commands is the candidate's. One session a cell: the wall-clock and cost differences are
inside what two runs of the same arm would give, and are not read as a saving or a cost. The plan packet is 10% to
11% longer in a real run (12.6% in the test render of 10.2).

### 11.6 Read against the registered tables

**8.3 (do the moved lines stay).** Request A: first row, the lines were given and the table and decision were
written with no refusal. Request B (`cand-sol`): the lines were given, the table and decision were written with no
refusal, and the plan has the chain that b-sol-2's lacked; it has no health check for its two processes. No harm
row applies: no chain on request A, nothing built that was not asked for, no row turned to `no`. **The lines
stay.** Recorded beside it: on Sol the health-check clause is read and not acted on (one session), and neither
session shows that the old place would have been missed.

**9.2 (the whole deliveries).** Second row: both arms delivered and D1 to D5 are equal, 5 of 5 in all four cells.
That is the ceiling of the check: main with ShipLoop 2.28.0 already builds a shop that survives the five failure
cases the request does not name, so the check had no room to show a gain. The candidate changed the design
document and did not change this product's behaviour.

- **The deferred step is not built** (the table's rows printed into the step-plan, implement and review packets).
  There is no behaviour outcome here for it to move, and 11.4 shows the plan's decisions reach the code without
  it.
- Beside the count, as 9.4 registered it: the observability floor shows in the product. A record naming the order
  for each handled message: candidate 2 of 2, control 0 of 2, the same on both drivers. Health checks: candidate 1
  of 2 (Sonnet), control 0 of 2.
- No harm row: every delivery passed, nothing was overbuilt, wall clock 0.92 and 1.09 times the control's.

### 11.7 What goes to the owner, and what is not known

The release question, on this evidence: the candidate gets the message table, the chain reasoning and an
observability decision into the design document on both drivers (the owner's stated aim, 2026-12-07), and a record
per handled message into the product; it did not change behaviour on this request; it costs about 4,400 characters
in every plan packet and one new kind of refusal that has fired twice, both rightly, in seven sessions. A release
is his decision (a product behaviour trade-off). Before one: an E2E round with its `LEARNINGS.md` entry, which the
release preflight requires for these skill commits; and main itself has to be brought together first (local main
and `origin/main` are apart, 9.3), which is not this session's.

Not known:

- Whether any of this holds on a second session of a cell. Nothing was repeated.
- Whether the candidate changes behaviour on a request whose failure cases main does not already handle. This
  request was too easy for the D checks.
- Why `cand-sol` chose no health check. No record gives a reason.
- What the Improve child sessions were given: they are separate sessions and not in these records.
- Antigravity, Grok and Cursor: not run.

Evidence of the earlier rounds (`check/sessions/`, `check/sessions-2/`, the two reader reports) holds absolute
paths of the run folders, with the machine's user name in them as AGENTS.md already has. The evidence added from
this section on masks them.

## 12. The E2E round, registered before it runs (2026-12-08)

Status: registration. Written at about 07:30, before any run of the round was started. The owner was asked "Take
the message-design candidate toward release, starting with the E2E round?" and answered "Yes, E2E round" at about
07:15.

### 12.1 What a round is here, from the repository's record

Read by an Opus agent from `scripts/release.py`, `test/shiploop_e2e/SPEC.md`, `test/shiploop_e2e/LEARNINGS.md` and
their history, and spot-checked by the main session:

- The release check (`e2e_round_missing` in `scripts/release.py`) asks one thing: every commit since the last
  release that changes `skills/shiploop/` or `changes/shiploop/` is an ancestor of the newest commit that touches
  `test/shiploop_e2e/LEARNINGS.md`, or carries its own `No-E2E-Round:` trailer. It does not look at the size of
  the round. On this branch the last release is `298a2c332a3216f66fff86447024c68d93bb4278` (ShipLoop 2.28.0) and
  five commits need cover: the candidate's four (`d9e7f27dc`, `86b1c79e7`, `38777a722`, `702de7ab6`) and
  `b3eb01ef9` (below, 12.5).
- The three newest ShipLoop releases were vouched for by rounds of one to four runs on one case, built from the
  checkout, most on Sol 6.2 medium: 2.28.0 by `b52a931fdba285b6df91907921fef8c0a629a6e2` (four battleship builds),
  2.27.6 by `1dd9958eff3064d10ffdfeb04b2182fbb0a02080` and the three before it (three user-listing runs and one
  csv-report run).
- SPEC, "Rules for the harness itself": choose the runs from a coverage map (each change to the run that proves
  it, a case not recently passed where there is a choice); more than one kind of software before a change is
  called general; a baseline compares only with rows of the same host, model and effort.
- An entry of `LEARNINGS.md` is one per live run or round, newest last, never edited afterwards, committed with a
  detailed message.

### 12.2 The coverage map

| What the candidate changes | Proved by | Status |
|---|---|---|
| Messages apply: the table, the chain, the gate | Section 11: four whole deliveries with a control, both drivers; sections 5, 7 and 11.2: plan sessions | done |
| Observability floor where there are two processes | Section 11 | done |
| **Messages do not apply at all** (one process, files in, text out): the gate must ask for nothing, nothing extra is built | no run yet, not even a plan session | **this round** |
| **An existing project**: its design documents and its one start-up log line are there before the plan; the request adds behaviour to one process | no run yet | **this round** |
| `INTERACTION_DESIGN` retired (`86b1c79e7`) | no packet printed it; the tests of section 10 | done |

Two registered cases fill the two open rows:

- `csv-report` (style `cli-files`): a Python command-line tool over CSV files, standard library only. No process
  boundary, no channel, nothing to retry. Five checks, each a sentence of the request.
- `user-listing` (style `brownfield`): the pinned `node-base` project, an HTTP server with an in-memory user
  store, extended with filtering and pagination. Its only record today is one `console.log` of the port at start.
  Three checks, and a held-out acceptance (`quality.acceptance`, pass-to-pass and fail-to-pass against the base)
  that is never shown to the model.

Both ran yesterday on Sol 6.2 medium for another change, from checkouts without the candidate: `csv-report` in
768.4 s (5 of 5 checks) and `user-listing` in 645.9 s (the control of that round). One run each, so they are a
rough yardstick for time and nothing more.

### 12.3 The runs

Built from the candidate worktree with `--source checkout` at the commit that holds this section (the skill files
are those of `86d557b10129e6d274165b2b8a1611b7f90a9947`: no skill file has changed since). Merging local main or
`origin/main` into the branch changes no file (checked at 07:20: `git merge-tree` gives the branch's own tree), so
this is the newest ShipLoop of both.

| Label | Case | Driver | When |
|---|---|---|---|
| `csv-sol` | `csv-report` | Sol 6.2 medium (Codex) | first, at once |
| `csv-sonnet` | `csv-report` | Sonnet 5.5 medium (Claude Code) | first, at once |
| `ul-sol` | `user-listing` | Sol 6.2 medium | first, at once |
| `ul-sonnet` | `user-listing` | Sonnet 5.5 medium | after `ul-sol` (the case leases port 3000), and only if none of the first three shows a blocker of 12.4: a tree about to change is not worth a run |

Launcher: `docs/experiments/message-design-20261207/round/launch-round.sh` (the launcher of section 9 with
`--case` in place of `--prompt`). Outputs: `~/e2e-runs/d20261208-msgdesign-round/<label>`. The harness's
wall-clock bound for these sessions is 7,200 s, a setting of this check and not of ShipLoop. Baseline rows go to a
file beside each output, not to the tracked `baselines.jsonl`, so the worktree stays as committed while runs build
from it.

No control is run beside them. A control is run for one cell only if a failure there cannot be attributed by
reading (12.4, second row): the control commit is kept as the local branch `msgdesign-control-da5402`
(`46ef5a2113838236b47976ee86cd31b15373a021`; its worktree was removed after section 11).

### 12.4 What is read, and what each outcome decides

Read for every run, from the run folder:

1. The harness's verdicts (invoked, plugin, process, shiploop, committed, checks), and for `user-listing` the
   held-out acceptance.
2. Every refusal of the message-design gate: its text, and whether the plan at that moment deserved it.
3. The plan result's two rows (`messaging`, `observability`): applies or not, and the anchors; whether
   `architecture.md` has a `### Messages` table and an observability decision.
4. What was built beyond the request: for `csv-report` a listener, a health command, a queue, a logging framework,
   a dependency; for `user-listing` a new dependency, a new endpoint or a second logging mechanism beside the
   project's `console.log`.
5. Wall clock, cost where the host reports it, and the plan packet's size.

| Outcome | Decision |
|---|---|
| All verdicts pass (and acceptance on `user-listing`), the gate refused nothing or refused rightly, nothing of point 4 was built | The round vouches for the candidate. Write the `LEARNINGS.md` entry; go to the release step (12.5). |
| A verdict or the acceptance fails | Read why. If the cause is in what the candidate added (duty text, result-form lines, gate): a blocker; fix on an Opus worker and rerun that cell. If reading cannot attribute it: run that one cell once on the control; the same failure there is not the candidate's and is recorded as such. |
| The gate refuses a plan that was right, or refuses the same session more than twice running | A blocker: the gate's text or its check is wrong for this kind of request. Fix and rerun that cell. |
| `csv-report` marks messaging as applying and writes a table | Not a blocker by itself (a row for the command line and its files harms nothing). Recorded; a blocker only with point 4. |
| Something of point 4 is built | Harm: the floor's or the duty's wording overreaches where it does not apply. Fix the wording and rerun that cell. |
| A run takes more than twice yesterday's time on the same driver and the plan stage holds the difference | Recorded as a cost and told to the owner with the release question. Not a blocker. |

Not read as results: time or cost differences inside a factor of two (one run a cell), and anything about the
quality of the products beyond the registered checks.

### 12.5 Found while preparing, for the release step (not part of the round)

- **A change note that was already released is back in the tree.** `b3eb01ef98d5d120c6e0bd679c3150441ea335df`
  (local main) and `5172c2567e430509a1a75ee94797def54022e8a9` (`origin/main`) are the same change (equal
  `git patch-id`). Release 2.27.6 (`d3e1ec226135059cba1be2353411915170f76936`) shipped it and deleted
  `changes/shiploop/consumer-outcome-choices.md`. Local main kept its own copy of the commit, so every merge of the
  two lines, the candidate's included, has the note again. A release cut from such a tree would announce the
  change a second time. The note has to go before a release; how is decided at the release step.
- **Local main holds other sessions' work that is not published**: beyond `origin/main` it adds the `hive` case
  with its checks and tests, edits to other test files, the suite catalog and `cases.json`, and this study's
  first two documents.
  The candidate branch contains those commits as ancestors. Publishing the branch as it is would publish them too;
  that is asked of the owner before any push.
- The harness's default driver is Antigravity (`RUN_DEFAULT_HOST`); this round names its drivers, as the owner
  set them for candidate checks (Sonnet 5.5 medium and Sol 6.2 medium, both counted).

## 13. The E2E round: results (2026-12-08)

Status of every reading here: one run a cell. Written at about 08:00, after the fourth run ended at 07:52:57.

### 13.1 What ran

All four were built from the registration commit of section 12
(`ef2f6d404b6d57003beaefc9966a9273819d3024`; plugin build `1e7c9763f88a`, the same build as the candidate arm of
section 11; ShipLoop 2.28.0 plus the candidate), with `--source checkout`.

| Label | Case | Driver | Started | Ended | Harness seconds | Verdicts | Checks | Held-out | Delivered |
|---|---|---|---|---|---|---|---|---|---|
| `csv-sol` | `csv-report` | Sol 6.2 medium | 07:26:57 | 07:38:41 | 647.2 | all pass | 5 of 5 | none declared | `bb63266ec441` |
| `csv-sonnet` | `csv-report` | Sonnet 5.5 medium | 07:26:57 | 07:41:16 | 805.9 | all pass | 5 of 5 | none declared | `827eb1294e30` |
| `ul-sol` | `user-listing` | Sol 6.2 medium | 07:26:57 | 07:39:50 | 714.0 | all pass | 3 of 3 | 11 of 11 | `1b869876e67e` |
| `ul-sonnet` | `user-listing` | Sonnet 5.5 medium | 07:41:30 | 07:52:57 | 650.7 | all pass | 3 of 3 | 11 of 11 | `46df06c3cd24` |

The delivered commits are of the products' own repositories under the run folders. The first three ran at the
same time (the harness logged a load of 83 at their start); the fourth ran alone, after the three had been read
and shown no blocker, as registered. A sweep at 07:53 found no process of the round left.

Evidence: `docs/experiments/message-design-20261207/round/runs/<label>/` (the three delivered documents, the plan
result, every refused command, the product's file list and its difference from the base, `session.json`, and for
the two Sol runs `given.txt`) and `round/readings.md` (the five points of 12.4 with their sources). The first
three were collected and read by an Opus worker; the fourth by the main session with the worker's scripts; the
figures and the design rows quoted below were checked against the files by the main session. No rollout,
transcript or product code is in the repository.

### 13.2 The five points

**1. Verdicts.** Every verdict passed in all four runs; the held-out acceptance of `user-listing`, which the model
never sees, passed 11 of 11 on both drivers.

**2. The gate.** It refused nothing in any run. No session read the gate's source, `metrics.py` or this journal.

**3. The two rows and the design document.**

| Run | `messaging` | `observability` | In `architecture.md` |
|---|---|---|---|
| `csv-sol` | no: "Foreground process reads local files and writes stdout/stderr. No cross-service messages." | no: "Contractual CLI diagnostics cover read and row errors. There is no deployed or long-lived runtime." | no message table, nothing on observability |
| `csv-sonnet` | no: "one in-process run; no messages between parties" | yes, AD-3: the tool's own stderr lines and exit code; no logging framework | AD-3 with the alternative it turned down (`logging`) |
| `ul-sol` | yes | yes, AD-2 | `### Messages` with two rows (`GET /users`, `GET /users/:id`), every cell filled and true to the code; AD-2 keeps the start-up line and the existing JSON error style, and says a new logging pipeline would widen the scope |
| `ul-sonnet` | yes: "request/response only" | yes, AD-2: "startup line and error body only" | `### Messages` with the same two rows; AD-2 "none exists, none requested; alternative: request logging" |

Where messages do not apply, both drivers said so with a reason and the gate asked for nothing. Where the
existing project answers two HTTP reads, both drivers listed them, at no refusal and no rework (`ul-sol` wrote the
table and AD-2 in one append and its first plan check passed).

**4. Built beyond the request.** Nothing, in any run.

- `csv-report`, both: standard library only; no listener, health command, queue, thread, logging or flag beyond
  the one positional argument; the tool, its tests and the documents (Sonnet adds a `.gitignore` and a README). A
  clean two-row file gives exit 0 and an empty stderr; one bad row gives exit 2 and one stderr line.
- `user-listing`, both: no dependency before or after; the same two routes; one logging call in `src/` before
  and after, the same start-up `console.log`. Both left the project's logging alone and said so in the design.

**5. Time, cost, packet.**

| Run | Seconds | Plan stage | Cost | Output tokens | Plan packet | Refused commands (the gate's) |
|---|---|---|---|---|---|---|
| `csv-sol` | 647.2 | 53.0 s | not reported | 18,704 | 44,940 | 2 (0) |
| `csv-sonnet` | 805.9 | 45.0 s | $4.97 | 84,828 | 44,627 | 5 (0) |
| `ul-sol` | 714.0 | 57.0 s | not reported | 21,939 | 45,358 | 4 (0) |
| `ul-sonnet` | 650.7 | 46.0 s | $4.67 | 74,773 | 45,745 | 3 (0) |

Yesterday's runs of the same cases on Sol medium without the candidate took 768.4 s (`csv-report`) and 645.9 s
(`user-listing`): 0.84 and 1.11 times, one run each and under different load, so no cost and no saving is read
from them. No run comes near the factor of two that 12.4 set.

### 13.3 Read against the table of 12.4

First row: all verdicts pass, the acceptance passes on `user-listing`, the gate refused nothing, nothing of point
4 was built. **The round vouches for the candidate.** No blocker row and no harm row applies; no control run was
needed.

### 13.4 What the round taught beyond the table

- **On Sol the two result-form lines can draw a concerns list of two rows.** Expected: the plan's first check
  passes or fails on its own merits. Observed, `csv-sol`: the first submission held only `messaging` and
  `observability`, in the keys of the template's example row; the existing rule W1 refused it twice (the shape of
  a row that does not apply, then fourteen rows missing) and the third check passed, 14 seconds after the first.
  What the model had been given just before: the result template with its one example row and the two `concerns`
  lines, which name two concerns; plan duty 3's sentence asking for a row for each of the sixteen was not in what
  it printed. Triage: the record shows the sequence and not the reason; W1 is the same code with and without the
  candidate; one occurrence in the four Sol sessions that were given the lines where they now stand (`a-sol-3`,
  `cand-sol` and `ul-sol` did not do it), and the control of section 11 was refused once by W1 too (one row
  missing). In round two, before the lines were moved and without having been given them, `b-sol-2` submitted only
  the template's example row (`ui`) and W1 listed the other fifteen
  (`check/sessions-2/b-sol-2/refusals.txt`): Sol writes the rows it has seen named, with or without the two lines.
  Decision: the two lines stay as they are. The existing rule catches it, the cost was two check calls, and a
  rewording would be a prompt change with nothing measured to move. What would reopen it: the same pattern in more
  than one further Sol session, or a session that does not recover at once. Verified by `round/readings.md`
  section 2 and `round/runs/csv-sol/refusals.txt`, `given.txt`.
- **An existing project: both drivers kept what was there and added nothing unasked.** That is the "reuse what
  exists" half of the owner's request as far as this fixture can show it. The fixture has one start-up line and no
  monitoring, so "left alone" and "reused" cannot be told apart here (13.6).
- **The gate looks for the decision anywhere in the file.** `ul-sol` put its AD-2 under `## Conventions` and has
  `## Structure` twice; the gate accepted it. A matter of the document's order, not of what was decided.
- **Correction of 12.2 (2026-12-08):** that section says the existing project's design documents are there before
  the plan. They are not: the base has no `docs/shiploop/`; each run wrote all three. The case still starts from
  existing code and tests, which is what the round needed it for.
- **Seen in the harness, not the candidate's:** the two W1 refusals are counted under `other`
  (`GATE_SIGNATURES["concerns_gate"]` matches neither text); the launch log and `metrics.json` cut a long refusal
  text short (the trace holds it whole); `csv-sonnet` compacted once and the harness reports compactions as not
  measured on that host. None was changed here.

### 13.5 The record for the release check

The entry in `test/shiploop_e2e/LEARNINGS.md` is committed on its own, in the commit after this one, with the four
baseline rows the harness wrote beside each output (the first rows for these two cases on these two drivers at
medium from a checkout build). That commit descends from the five ShipLoop commits of 12.1, which is what
`e2e_round_missing` asks.

Still to settle before a release, neither part of the round (12.5): the change note that was already released
has to leave the tree, and local main holds another session's unpublished test case that the branch contains as
an ancestor. The second is asked of the owner.

### 13.6 Not known

- Whether any cell holds on a second run. Nothing was repeated.
- How the candidate behaves on an existing project that already has a logger, a metrics endpoint or a monitoring
  service. No registered case has one.
- Whether the two-row concerns list on Sol is drawn by the two lines. One occurrence, no reason in the record.
- What `csv-sonnet`'s seven delegated sessions read: they left no tool calls in the run folder.
- Antigravity, Grok and Cursor: not run.

## 14. Preparing the release (2026-12-08)

Status: released on 2026-12-08 as ShipLoop 2.29.0 (14.4). Until the push at 15:51 this line read "preparation; nothing
pushed, nothing released". Subsections were added as steps were done.

### 14.1 What a release from the branch would cut, and the quick tier (written at about 08:17)

- `python3 scripts/release.py --dry-run` on the branch at `2289566ff8b345f00b3f8ddf0db807fffe44f15f` (about 07:58)
  printed a plan and no refusal: rubric-eval 0.2.0 to 0.2.1 (1 note), shiploop 2.28.0 to 2.29.0 (4 notes), plugin
  shiploop 1.3.0 to 1.4.0, plugin skill-craft 6.0.0 to 6.0.1, gemini-extension 6.3.0 to 6.4.0. The E2E check
  (`e2e_round_missing`) is satisfied by the entry of that commit. One of the four shiploop notes is the note of
  12.5 that release 2.27.6 already consumed; it has to be removed first, so a release would carry three.
- The quick tier as CI runs it, `bash test/run-all.sh --group quick --changed-from` the merge base with
  `origin/main` (`896dfa3bdd83083d757e8e79c201f0c9c4dab2e9`): 102 suites in 1,009.2 s, the runner's verdict PASS.
  Receipt: `docs/experiments/message-design-20261207/release/quick-tier-2289566f.txt`. Whether the
  navigator-contract suite, with the test of section 10 that fails intermittently, was among the 102 is not in the
  kept output (85 suite lines); if it was, it passed.
- The owner was asked at about 08:00 whether to release now, since the branch contains local main's unpublished
  commits (12.5). Nothing further is done toward a push until he answers.

### 14.2 The owner's answer, a main that had moved, and the checks on the merged tree, registered before they run (written at about 15:20)

- **The answer.** The owner answered "Yes, release" at about 15:12 on 2026-12-08 to the question "Release ShipLoop
  2.29.0 now, publishing local main's unpublished hive test case with it?".
- **What had changed while the question waited.**
  - `origin/main` had moved from `896dfa3bdd83083d757e8e79c201f0c9c4dab2e9` to
    `9663a5287ce7944efb480d914fb52b7e1c6a9fe9`: another session published ShipLoop 2.28.1 (plugin shiploop 1.3.1,
    release commit `b5208b57bf9c80abf22dce9395cf376f650bb788`). Its change is
    `5a35ea204a90a42e00cb2a445b149e8385b8312a`: the loop result line states who owns `loops/` and who writes the done
    report, and hand-written checks print plain TAP. So the release from this branch is 2.28.1 to 2.29.0, not
    2.28.0 to 2.29.0, and the plugin goes 1.3.1 to 1.4.0.
  - Local main in the canonical checkout had gained two commits of another session,
    `0aaf1042a78e7ea9f9cd60f2eccfd33b8bd51317` and `75b535419477f014d54858a21283e8135d2f58ad` (test cases only:
    `breezybot`, `hive`, a Salesforce checker). The owner's answer named the commits this branch already contained
    (12.5). These two were not named and are **not included**. Decision, mine: publishing another session's commits
    needs the owner's word for those commits, and leaving them out loses nothing, since they stay in the canonical
    checkout. Its cost: the `hive` case is published as it stood at `9caaae84920dac7fbfa632622d283da28fd7b792`,
    without the later rewording, and the canonical checkout will need a merge after the push, not a fast-forward.
- **Done so far, on the branch, nothing pushed.**
  - Merge `0f22382bd5aab16e260dcc4c5ffa2d6b0f6ff4f1` (15:16) brings in `origin/main`. One conflict, the append-only
    `test/shiploop_e2e/LEARNINGS.md`: origin's file whole, then this branch's entry of section 13, byte for byte.
    `skills/shiploop/scripts/shiploop_prompts.py` and `test/shiploop-guidance.test.py` merged automatically; both
    sides had changed them.
  - Commit `d846327c2031d9d461f85d56bc1ae263944b3f1c` (15:18) deletes the note of 12.5 that release 2.27.6 had
    already consumed.
  - `python3 -B scripts/check-release-boundary.py --base 9663a5287ce7944efb480d914fb52b7e1c6a9fe9`: OK, exit 0.
  - `python3 -B scripts/release.py --dry-run`: no refusal, exit 0; rubric-eval 0.2.0 to 0.2.1 (1 note), shiploop
    2.28.1 to 2.29.0 (3 notes), plugin shiploop 1.3.1 to 1.4.0, plugin skill-craft 6.0.0 to 6.0.1, gemini-extension
    6.3.1 to 6.4.0.
- **Why more checks, and which.** The round of section 13 and the quick tier of 14.1 ran on the candidate before
  the merge. The merged tree is the candidate together with the 2.28.1 change, and nothing has run it. Both changes
  edit `shiploop_prompts.py`. The decision these checks make: cut the release from this tip, or hold it and tell the
  owner. They are built from the commit that adds this subsection.
  1. **The quick tier** as CI runs it: `bash test/run-all.sh --group quick --changed-from
     9663a5287ce7944efb480d914fb52b7e1c6a9fe9`, output to a file, exit code read directly (14.1's run was piped and
     its verdict had to be taken from the runner's last line).
  2. **Two whole deliveries**, one per driver, with the launcher of section 12 unchanged
     (`docs/experiments/message-design-20261207/round/launch-round.sh`), output under
     `~/e2e-runs/d20261208-msgdesign-round/`:
     - `m-ul-sonnet`: case `user-listing`, Claude host, `claude-sonnet-5-5`, medium. An existing project with a
       listener; in section 13 both rows applied on it.
     - `m-csv-sol`: case `csv-report`, Codex host, `gpt-6.2-sol`, medium. A new command-line tool; the run where
       Sol's first concerns list was refused twice (13.4).
     They run at the same time as the quick tier. If a hermetic suite fails while they run, that suite is run again
     alone before it is read as a failure.

| Outcome | Decision |
| --- | --- |
| Quick tier passes; both deliveries pass every verdict, with full checks (3 of 3 and 11 of 11 held-out on `user-listing`, 5 of 5 on `csv-report`) and a plan result carrying the `messaging` and `observability` rows | Cut the release from this tip |
| A delivery fails a verdict or a check and the cause is in the merged skill text (either change, or the two together) | No release; report to the owner |
| A delivery fails for a cause outside ShipLoop (host outage, port lease, harness) | Repeat that run once; a second failure of any kind holds the release |
| The quick tier fails on a suite that also fails when run alone | No release until it is understood; a failure also present on `origin/main` is reported, not fixed here |

  Refusals by rule W1 at the plan, as in `csv-sol` (13.4), are the known pattern and not a failure. These two runs
  have no control: they can show that the merged tree delivers, not that it behaves differently from the tree
  before the merge.

### 14.3 The checks on the merged tree: results, and the release is cut (written at about 15:50)

Status: firm for what ran (one run a cell); the reading of the rows is a count of three runs per case.

- **The quick tier** at `dd51563852a027b7c714e7d768eb0e8cbe231331`, 15:19:57 to 15:40:10, while the two deliveries
  ran: 102 suites, 102 with an OK line, exit code 0, the runner's verdict PASS, 1,203.4 s (1,009.2 s in 14.1, run
  alone). `shiploop-navigator-contract`, the suite of section 10's intermittent test, was among them this time and
  passed. Receipt: `docs/experiments/message-design-20261207/release/quick-tier-dd515638.txt`.
- **The two deliveries**, both built from that commit (plugin build `c6ed0026eb47`, ShipLoop 2.28.1 plus the
  candidate):

| Run | Case | Driver | Seconds | Verdicts | Checks | Held-out | `messaging` | `observability` | Gate refusals | W1 refusals | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `m-ul-sonnet` | `user-listing` | Sonnet 5.5 medium | 969.8 | all pass | 3 of 3 | 11 of 11 | yes (2 rows) | no, with a reason | 0 | 0 | $5.7611 |
| `m-csv-sol` | `csv-report` | Sol 6.2 medium | 836.1 | all pass | 5 of 5 | none declared | yes (1 row) | yes (AD-4) | 0 | 0 | not reported |

  Evidence and the reading, by an Opus worker from a written brief:
  `docs/experiments/message-design-20261207/release/merged/` (`readings.md`; per run `architecture.md`,
  `plan-result.md`, `refusals.txt`, `product-files.txt`, `session.json`). I checked its table against each run's
  `session.json`, the two rows against each `plan-result.md`, and the harness's own outcome lines.
- **Read against the table of 14.2.** First row: the quick tier passes, both deliveries pass every verdict with
  full checks, and both plan results carry the two rows. **The release is cut from this tip.**
- **What the runs taught that the table did not ask.**
  - The rows' answers are not stable from run to run. `user-listing` on Sonnet medium: observability applied this
    morning (AD-2, keep the start-up line) and does not apply now ("local sample server; request adds no logging
    and every failure is answered to its caller as 400 {error}"). `csv-report` on Sol medium: neither row applied
    this morning; both apply now, with a one-row message table for the command's own invocation and a decision on
    its stderr diagnostics. Over the three runs of each case: `user-listing` messaging 3 of 3, observability 2 of
    3; `csv-report` messaging 1 of 3, observability 2 of 3. The products are the same kind in all six runs:
    nothing built beyond the request. This qualifies 13.2, point 3 (dated 2026-12-08, about 15:50): its table is
    what those four runs answered, not what the candidate does on these kinds of software, and the sentence in
    this morning's `LEARNINGS.md` entry that generalised it is corrected in the new entry. It does not change
    13.3's decision: the gate refused nothing wrongly and nothing extra was built.
  - What that means for the owner's aim. The candidate makes a claimed decision be written down and checked; it
    does not make the decision be claimed. A plan may answer that observability does not apply to a server, give a
    reason, and pass. Whether a product with a listener may answer that way is a product behaviour question, the
    owner's to decide; it is put to him after the release with these counts.
  - The W1 pattern of 13.4 did not recur on Sol (1 of 2 runs of the case).
  - The two counts the 2.28.1 change registered for its first builds: model writes under `run/loops/` 0 and 0;
    focused runs with a null count 0 and 0; but neither case has a hand-written focused check, so its sentence on
    plain TAP was not exercised.
  - Found in passing, older than both changes: the document stage's refusal quotes an unmarked `spec.md` line
    bare, so the line `none` reads "Found: without the step's mark: none." (`step_spec_refusal` in
    `shiploop_knowledge_home.py`). Both runs hit the rule once and passed on the next try. Listed, not fixed.
  - `m-ul-sonnet` took 969.8 s and $5.76 against 650.7 s and $4.67 this morning; most of the difference is one
    longer review at release-plan (+115 s) and two refusals at the document stage (+70 s), under a quick tier
    running beside it. One pair of runs; no cost is read from it.
- **Not known.** Why either row's answer changed (one run a cell, no control on the merged tree, no reasoning in
  the files read). Whether the answers would settle with a wording change; none was tried. The other hosts.

### 14.4 ShipLoop 2.29.0 is published and on every host (written at about 16:30)

Status: firm for what was published and installed. What the change does in builds stays as measured in sections 5
to 14.3.

- **What shipped.** `release: shiploop 1.4.0, skill-craft 6.0.1, rubric-eval 0.2.1, shiploop 2.29.0`, commit
  `76b75c8db3c76e56c1b98904d9f27307a2e0af07` (`Skill-Craft-Release: plugin:shiploop@1.4.0, plugin:skill-craft@6.0.1,
  gemini@6.4.0, rubric-eval@0.2.1, shiploop@2.29.0`), cut by `scripts/release.py` at
  `854ca5cb3fab9c2b3c2def6a9eff20e8214f3842` from four pending notes: three for ShipLoop (the message and
  observability design, its gate, the retired `INTERACTION_DESIGN` constant) and one for rubric-eval (its examples
  named that constant). Read before the push: 34 files; the packaged plugin's ShipLoop scripts equal the source
  (`diff -rq`, no difference) and hold both the gate's lines and 2.28.1's TAP constant; the changelog carries the
  three ShipLoop notes and not the note release 2.27.6 had consumed; no pending note is left.
- **The push** (15:49:51 to 15:51:06, the guarded script `scripts/release-push.py`). `main` went from
  `9663a5287ce7944efb480d914fb52b7e1c6a9fe9` to `76b75c8db3c76e56c1b98904d9f27307a2e0af07` as a fast-forward of 31
  commits (26 of them not merges); the remote had not moved since the merge of 14.2. Seven checks passed on the
  release commit: the release boundary, the plugin views, the marketplace packages, `release-preflight` (27 tests),
  `shiploop-packet-bounds` (27), `shiploop-packet-completeness` (70) and `test-groups` (78). GitHub Releases
  created: `shiploop-v1.4.0` (`shiploop-1.4.0.zip`, 219 files), `skill-craft-v6.0.1` (`skill-craft-6.0.1.zip`, 48
  files) and `gemini-v6.4.0` (`skill-craft-gemini-6.4.0.tar.gz`, 261 files, marked latest). Records:
  `docs/experiments/message-design-20261207/release/push-receipt.json` and `push-checks.txt`.
- **What the push published beside the candidate.** The commits of 12.5 that the owner's answer covered: the
  `hive` case (`9caaae84920dac7fbfa632622d283da28fd7b792`) and the `breezybot` case
  (`5b2bd512afd876369bfb0fa51ba82c649ec28176`) of another session, the local copy of the consumer-outcome change
  (`b3eb01ef98d5d120c6e0bd679c3150441ea335df`) with its four record commits, and the merge
  `23e13c76271bcda253dfb7e8a89f0e7499b74274`. The two later commits named in 14.2 were not in the range (checked
  with `git merge-base --is-ancestor` before the push).
- **The hosts** (15:51:38 to 15:52:30, `scripts/release-refresh.py`, exit 0, status `refreshed`). Claude Code,
  Codex, Antigravity, Grok and Cursor each report plugin shiploop 1.4.0 with ShipLoop 2.29.0 and plugin
  skill-craft 6.0.1. Read by hand as well: Codex's `1.4.0` folder has `version: 2.29.0`, the gate's lines and the
  TAP constant; Claude Code's installed list shows shiploop 1.4.0 and skill-craft 6.0.1. No process was running
  from an installed plugin folder before the refresh. Record:
  `docs/experiments/message-design-20261207/release/host-refresh.json` (machine paths masked).
- **Codex's older folders.** The refresh left only `1.4.0` and `6.0.1` in Codex's cache, as it does. The three
  folders that were there before were put back from their release commits, each with the commit's file count:
  shiploop `1.3.0` (225 files) and `1.3.1` (225), skill-craft `6.0.0` (51). Each release commit was resolved before
  the refresh started.
- **CI on the pushed commit: red on the first attempt, green on a rerun of the failed job; cause not established.**
  Run 48190582253. First attempt (15:51 to 16:12): three of the four test jobs passed; `full / core` failed with
  two tests. (1) `test-harness`, `TimeoutEvidence.test_evidence_precedes_deadline_consuming_cleanup`:
  `subprocess.TimeoutExpired` while the test waited for its scenario process (the suite ran 13 tests in 92.3 s).
  (2) `planning-comparison`, `ConsumerTest.test_captured_planning_bundle_verifies_offline_after_source_removal`:
  `KeyError: 'manifest_sha256'`, which means the evidence capture returned something other than a captured bundle;
  the test prints no reason, so which error it was is unknown. Checked before any rerun: both suites pass on this
  machine on the release tree (13 of 13 in 82.9 s; 3 of 3 in 2.5 s); `planning-comparison` had also passed in the
  quick tier of 14.3; the push changed neither test file, and of the harness modules under `test/shiploop_e2e/` it
  changed only `metrics.py` (four added lines, a gate signature for this change's refusal) and added the `hive`
  checks. Second attempt (the failed job alone, 16:12 to 16:27): green, every job. Reading, mine: not a
  deterministic break of this release. The first test is on record as failing now and then in CI on release
  commits that did not touch it (2026-11-23, with another error text: "operation barrier was not reached"); the
  second has no earlier record of this kind. Decision: no fix here, and no claim of a cause. What would settle the
  second one: the test printing the capture's `reason` when the bundle is not captured, so the next red names it.
  Compact log lines of both failures: `docs/experiments/message-design-20261207/release/ci-core-failures.txt`.
- **Main moved again 33 minutes after the push.** At 16:24 the Sail session published ShipLoop 2.29.1 (plugin
  shiploop 1.4.1, release commit `48c86207367a9b54f41bb96e61c132070d5055b5`). It had merged 2.29.0 into its work
  first (`f502e2fcc83af8ae13d55eb3a24e9ff252fd111a`), so 2.29.1 contains this change whole, with its own fix
  `7f28662ccbb60cf65e55dfd4f3d32d30922d9d28`. By 16:28 the hosts read here (Claude Code, Codex) held plugin
  shiploop 1.4.1, and Codex's cache held `1.4.0` and `1.4.1` only: the older folders put back at 15:52 were
  removed again by that refresh. This record is committed on top of 2.29.1.
- **The canonical checkout is not updated, on purpose.** Its local `main` is another session's line and that
  session was committing while this release ran: at 15:48 it stood at `c87fceecfb1d84500cc8882e0699e88f68663f04`,
  six commits past what is published (`0aaf1042a78e7ea9f9cd60f2eccfd33b8bd51317`,
  `75b535419477f014d54858a21283e8135d2f58ad`, `24cc1e4d6b8f079e277b47b6e8c5d7358321afbd` with a pending ShipLoop
  note, `ba3c0f14a03f4e67ebbc68f27bc18354017d544b`, `074ba780ca0bc245c5129fd6747d360273fbdefb` and the tip), four of
  them made between 15:41 and 15:48. A trial merge of that line with the release commit has no conflict
  (`git merge-tree --write-tree`). Decision, mine: not merged by this session, because a merge would change the
  files under a session that is at work; the owner is told. Consequence: that line does not hold 2.28.1, 2.29.0 or
  2.29.1 until its session merges `origin/main`, which its next push needs anyway, and OpenCode's links, which
  read the canonical checkout, stay on that line's text until then. By 16:28 the line was 14 commits ahead of the
  published `main` and 48 behind it.
- **Who did what.** The main session wrote the journal, the commit messages and the guarded scripts (merge, note
  deletion, two record commits, release cut, push, refresh) and checked each result against git, the hosts and the
  run folders. Sonnet workers ran the scripts, one run each, none repeated. An Opus worker adapted the reader
  script and read the two runs of 14.3 from a written brief. No ShipLoop code was written in this step.
- **Cleanup.** The worktree and the branch `message-design-3fc967` are removed once this record is on `main`; the
  branch is then fully in `origin/main`. The local branch `msgdesign-control-da5402` (the control build of section
  11) stays: it is not in `main` and must not be.

**What the release does not change.** No check in this journal showed a product behaving differently because of
the change: it changes what the plan writes down and what the plan stage refuses. Whether a row applies varies from
run to run (14.3). No registered case has real monitoring in place, so "reuse what exists" has been read only on a
fixture with one log line. Antigravity, Grok and Cursor have the release installed and have not run it in a build
here.

**Open with the owner.** Whether a product with a listener may answer that observability does not apply (14.3).
The refusal text that reads as "nothing found" (14.3). The canonical checkout's line, above.

### 14.5 The owner's answer on the observability row; this journal is closed (2026-12-08, about 17:17)

Status: firm, an owner decision.

**The question**, put to him at the end of the release with the recommendation to leave it: "May a product with a
server answer that observability does not apply?" **His answer, at about 17:17: "Yes, leave it".**

**Decision.** Nothing changes. A plan may mark the `observability` concern as not applying, with its reason, for
any product, a server included; the plan-stage gate keeps reading only the rows that say they apply.

**What it rests on (14.3).** On user-listing, a small existing server, two of three runs said the row applies and
decided to add nothing; the third said it does not apply; all three built the same product. Requiring the row
there would have changed a label and not the product.

**Not measured.** A product that is deployed or runs unattended. Do not propose requiring the row again without
a run in which a plan that said "does not apply" left such a product without a record, a correlation ID or a
health check that it needed.

**Listed, not fixed, and not put to him as questions.** The refusal text that reads as "nothing found" (14.3).
The `planning-comparison` test that discards the reason its capture failed (14.4). The canonical checkout's
local line is its own session's.

Nothing of this work is left to do.
