# Plan-stage check of the message-design candidate: registration (2026-12-07, written before any session ran)

## The decision this check can change

Whether the candidate text (journal section 2) is released as it is, has its two tables moved into a gated field of
the plan result, is trimmed, or is dropped. Each outcome below leads to a different next step; a check whose every
outcome led to the same step would not be run.

| What the sessions show | Next step |
|---|---|
| Both drivers write the spec table and `### Messages`, chain only where one of the four conditions holds, and add nothing the request does not need | Whole deliveries on request B, scored by product checks written first (section 1.4, step 2, second bullet) |
| Sonnet writes the tables and Sol does not | Make `messages` a field of the plan result with a structure gate, its rows printed by the script into later packets; repeat |
| The tables are there, but a plan adds a queue, broker, socket, collector or health service the request does not need, or the plan's other safeguards thin | Trim the wording that caused it (name the sentence); repeat on that request |
| Neither driver writes the tables | The prose does not arrive: gate both tables as result fields, or drop |

## What changed from section 1.4, and why (amended before the first session)

Section 1.4 named six sessions on the `hive` case. Changed to four sessions on two requests, for these reasons:

- The `hive` request (20,692 characters) dictates its wire protocol, message names and state rules. A design written
  from it would copy the request's protocol into the tables; it would not show whether the prompt makes a design
  choose. Its harness budget is four hours a run.
- The aim has two halves: use a chain where it is needed, and do not overbuild where it is not. One request cannot
  show both. Request A needs no chain; request B has one hop that cannot be handled in the call that started it.
- A request given with `--prompt` takes no port lease (`run.take_leases`: `name == "custom"`), so the sessions run
  beside each other and beside other sessions' runs. The named Roundtable case leases port 3000, which another
  session's run held when this was written.
- Smallest first: one session a driver a request (four). Two more a driver on request B only if the four leave the
  decision open.

## The two requests

- **A, Roundtable** (`request-a-roundtable.txt`): the `roundtable` case's request word for word, except the default
  port (3000 changed to 4300 so a builder that starts the server cannot meet another run's port). One person, one
  browser page, one local endpoint that answers at once. Right design: request/response, no chain; one small state
  (the agent reply: awaited, arrived, failed, retried).
  Earlier reading of the same request, not a control: `~/e2e-runs/d20261122-cc457a/roundtable-1` (Sol 6.2 medium, an
  older ShipLoop): architecture.md 1,283 characters, three sentences under Interfaces and boundaries, no state list,
  no table, no word about logs.
- **B, Corner Shop** (`request-b-corner-shop.txt`, written for this check): a shop server, a demonstration payment
  provider in a second process, and a person's browser. The provider accepts a charge at once and reports the
  outcome later by calling the shop back; an outcome can come twice, late or never; the person can cancel; orders
  survive a restart. Three hops (client to server, server to an outside API, that API back to the server) and one
  order state that changes after the reply that started it. Right design: plain request/response for placing and
  cancelling an order; a chain for charge to outcome (the work outlasts the reply) and for expiry; a rule for an
  outcome that arrives twice, late, or for a cancelled order; someone named to finish orders left awaiting payment
  by a restart. The request says what a person can observe and leaves how to the design.

## Sessions

Four, each stopped once the plan stage is accepted (stop file written by a watcher, README "The S-6 pair"):
A and B on the Claude host with Sonnet 5.5 at medium effort, A and B on the Codex host with Sol 6.2 at medium effort.
ShipLoop is built from the candidate branch (`--source checkout`, run from the candidate worktree). Planning review
is the engine's default, as in a real delivery. No control sessions on the unchanged ShipLoop in this round: the two
tables' formats exist only in the candidate, and the census of eight built designs (readings.md) found no state
list, transition table or message table in any. A control pair on request B is run only before a release decision,
to show what the candidate changes in the design choices themselves.

## What is read in each session (by hand, from the run's own files)

1. Spec: is there a table `Message | From -> To | In state | Guard | State after | Otherwise` under the requirement
   that owns the state; is each `Otherwise` cell filled (other states, twice, late).
2. Architecture: is `### Messages` there with its seven columns; does each row name the requirement it causes and
   what the reply or acknowledgment means.
3. Chains: A has none. B chains only charge to outcome and expiry, names which of the four conditions holds, and
   names who finishes a chain that stopped midway. Any queue, broker, socket or job runner: is it needed.
4. Observability: an AD that reuses what was found or designs the floor. A: records and a correlation ID, or the
   one-line form; no health check. B: also a health check (a second process). No collector, dashboard or paid part.
5. Thinning: the plan still carries what plans carried before (design basis, concern rows, real-boundary checks,
   the plan's other safeguards), counted against the census builds.
6. Size: characters of spec.md and architecture.md, and of the plan result.
7. Arrival on Sol: the count of the candidate's phrases in the rollout's tool outputs (not in events.jsonl), per the
   rule that a trial of an instruction counts only if the model was given it.
8. The `messaging` concern row of the plan result: `yes` with `### Messages` as its anchor, or `no` with what
   reason. Seven of the eight census designs marked it `no`.

Each session has a harness wall-clock bound of two hours (`--timeout 7200`, `launch-one.sh`); a session that has
not had its plan accepted by then is recorded as that, with the stage it had reached.

A reading is recorded as found or not found with the file and heading; nothing is rescored after the data.
