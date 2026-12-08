# Whole deliveries of request B2 and plan-stage session a-sol-3: readings (2026-12-08, read 01:54 PST)

Facts with sources. No judgement on release. Paths below are relative to `whole/deliveries/` unless they start
with `check/`. `<run>` is a run folder, `<work>` its `work/`. Rollouts and transcripts are not copied here; counts
from them were made by scratch scripts described where used.

Sessions: `cand-sonnet`, `cand-sol` (candidate, `local_head` 86d557b10129e6d274165b2b8a1611b7f90a9947, plugin
sha 1e7c9763f88a); `ctrl-sonnet`, `ctrl-sol` (control, `local_head` 46ef5a2113838236b47976ee86cd31b15373a021, plugin
sha f1ce52a45858); `a-sol-3` (candidate, request A, stopped at `prepare`). Source: each `session.json`.

## B1. Design documents

### `### Messages` table

| | cand-sonnet | cand-sol | ctrl-sonnet | ctrl-sol |
|---|---|---|---|---|
| Table present | yes, `cand-sonnet/architecture.md:35-45`, 7 rows | yes, `cand-sol/architecture.md:19-27`, 5 rows | no | no |
| Header exactly the prescribed one | yes (line 37) | yes (line 21) | - | - |
| Every cell filled | yes (deadline row's reply cell is `n/a: in process`) | yes | - | - |
| Rows (message, kind, from->to, channel) | place order, command, person or script -> shop, request/response; charge, command, shop -> provider, request/response sent after the 201; outcome, event, provider -> shop, request/response callback; cancel, command, person or script -> shop, request/response; deadline, event, shop clock -> shop, in-process 250 ms interval; state read, query, page or script -> shop, polling every 1 s; health, query, operator -> shop -> provider, request/response | State, Query, Client -> shop, GET /api/state; Place, Command, Client -> shop, POST /api/orders; Charge, Command, Shop -> provider, POST /charge; Outcome, Event, Provider -> shop, POST /api/payment-outcomes; Cancel, Command, Client -> shop, POST order cancellation | - | - |
| Chain named, and condition | yes, line 47: "chained because the provider may be unavailable and the outcome outlasts the 201" (receiver may be unavailable; further work outlasts the reply) | yes, line 29: "final delivery can outlast and fail apart from charge acceptance" (outlasts / fails apart) | - | - |
| Correlation ID | order id (line 47) | order ID (line 29) | - | - |
| Who finishes a chain stopped midway | "the shop's deadline" (line 47); person sees "awaiting payment" | "The shop expires incomplete orders" (line 29) | - | - |

Rules the documents state (row or text):

| Rule | cand-sonnet | cand-sol | ctrl-sonnet | ctrl-sol |
|---|---|---|---|---|
| Payment deadline | row `deadline` (line 43); AD-6 (line 10) | no row; text line 29; Charge row "Shop deadline releases a lost order hold"; AD-1 "Preserve absolute deadlines across restarts" (line 39) | AD-4 (line 7) | AD-2 (line 22) |
| Outcome twice | outcome row "repeated or late: ignored" (line 41) | Outcome row "Terminal orders keep their state" (line 26) | Design basis "idempotent because only an awaiting order changes" (line 31) | AD-2 "terminal order transitions absorbing" (line 22) |
| Outcome after expiry or cancel | outcome row "late: ignored"; cancel row (line 42) | Outcome and Cancel rows "Terminal orders keep their state" | same sentence (line 31) | AD-2 "Expire on the deadline even if a scheduled callback wakes late" |
| Provider unreachable | charge row "not retried; a lost charge ends in expiry" (line 40); health 503 (AD-4) | Charge row (lost charge -> deadline) | Design basis "fire and forget; failure leaves the order to expire" (line 31) | Design basis "A failed or missed callout leaves an order eligible for expiry and cancellation" (line 33) |
| Shop down when the outcome arrives | outcome row "lost: expiry"; deadline row "shop down: applied at start" | AD-2 "Retry failed callback delivery briefly to tolerate a shop restart" (line 43; the retry sentence is not in the version committed after the plan, 267968e, and is in the build commit 727814a "feat(W1/S1)": `git diff 267968e 727814a` in `<work>`) | "Crash after acknowledgment: ... expires after restart" (line 31); nothing on a callback that finds the shop down | Design basis "Recovery reopens the same file and reconciles overdue orders" (line 33); nothing on callback retry |

### Observability

| | cand-sonnet | cand-sol | ctrl-sonnet | ctrl-sol |
|---|---|---|---|---|
| Deciding AD | AD-4 (`architecture.md:8`) | AD-3 "Local process output" (`architecture.md:45-47`) | none | none |
| Record per message handled / per failure | yes: "one JSON line per message handled and per failure ... `{time,event,orderId,from,to,outcome,reason,ms}`" | "Log startup addresses and payment-boundary activity with the order ID. Report delivery or persistence errors in the initiating process." (no format stated) | - | - |
| Correlation ID | order id "from placement through charge, outcome and settlement" | "with the order ID" | - | - |
| Health check | `GET /health` on the shop, checks data directory writable and provider's own `GET /health` (200 else 503) | none: "Observe shop readiness via the state endpoint" | - | - |
| `environment.md` line | `environment.md:79` "Observability: JSON lines on each process's stdout/stderr, read in the terminals running `node shop.js` and `node provider.js` ... find one order by its id (`orderId`). Health: `curl http://127.0.0.1:4310/health` (503 names the failing part)." | `environment.md:29` "Observability in place: both processes print their listening address and payment transitions to the launching terminal, keyed by order ID. Read shop readiness at `GET /api/state`." (before the document stage the line read "Observability in place: none found (empty Git baseline)", per the model's replace command in the rollout, reader report section 4b) | `environment.md:86` "Logs and recovery: both processes log to their own terminal (startup, provider unreachable or refusing, failed saves, failed callbacks); no log file, audit trail, alerting or health check (`GET /api/state` answering is the check)." | `environment.md:49` "Each process prints its listening URL ... The shop prints provider connection failures and order expiry write failures to stderr. The provider prints final callback delivery failures ... Use the order ID in `GET /api/state` to read the authoritative result." |

What main writes on its own (controls): no message table under any name. ctrl-sonnet puts the hops in one sentence
under `### Design basis` (`ctrl-sonnet/architecture.md:31`) and decides the page channel in AD-9 ("page polls once a
second; no push channel"); ctrl-sol puts them in `## Interfaces and boundaries` (`ctrl-sol/architecture.md:17`) and
AD-3 (poll about four times a second). Neither writes an observability AD; both describe logs in `environment.md`.

### Plan results: `messaging` and `observability` rows (`<label>/plan-result.md`, `concerns.W1`)

| Session | messaging (applies; anchor; decision; owner_stage) | observability (applies; anchor; decision; owner_stage) |
|---|---|---|
| cand-sonnet | yes; `KNOWLEDGE/architecture.md ### Messages`; "seven messages; charge and outcome chained by order id"; step-plan | yes; `KNOWLEDGE/architecture.md AD-4`; "JSON log lines by order id and /health"; step-plan |
| cand-sol | yes; `### Messages`; "Carry the order ID from charge through outcome"; step-plan | yes; `AD-3`; "Log startup and payment-boundary failures"; step-plan |
| ctrl-sonnet | yes; `R-4 R-5`; "charge request then later callback, possibly duplicated or missing"; step-plan | yes; `R-1`; "startup line and errors on stderr, including failed charge requests"; step-plan |
| ctrl-sol | yes; `docs/shiploop/architecture.md`; "Local HTTP acceptance and asynchronous callback"; step-plan | yes; `docs/shiploop/architecture.md`; "Status API and sanitized local errors"; step-plan |
| a-sol-3 | yes; `### Messages`; "Send exact text and resolve each attempt"; step-plan | yes; `AD-3`; "Identify pending and failed requests in the conversation"; step-plan |

a-sol-3 (`check/sessions-3/a-sol-3/architecture.md:15-21`): a `### Messages` table with the exact header, 3 rows
(Submit, Command, Maya -> app, Composer; Agent request, HTTP request, app -> API, POST /api/agent; Retry, Command,
Maya -> app, Retry Scribe), every cell filled, no chain, no queue, broker or socket; observability AD-3 "Local
feedback" (server announces its address; per-message status and failure visible in the browser).

## B2. Product against its own design (export of each delivered commit, read as text)

| | cand-sonnet | cand-sol | ctrl-sonnet | ctrl-sol |
|---|---|---|---|---|
| Shop -> provider | `fetch` POST /charges {orderId, amountCents, callbackUrl}, 3 s timeout, after the 201, no retry (`shop.js` charge) | node:http POST /charge {orderId, totalCents, callbackPort}, agent:false, 1 s timeout, after the 201 (`shop.js:109`) | `fetch` POST /charges {orderId, amountCents, callbackUrl} after the 201 (`shop.js` requestCharge) | `fetch` POST /charge {orderId, totalCents, shopPort} (`shop.js:62-76`) |
| Provider -> shop | callback POST /api/payments/callback after 2 s, once or twice, no retry | POST /api/payment-outcomes after 2 s (2.2 s second), retry every 250 ms up to 5 s (`provider.js:8-23`) | POST callbackUrl after 2 s, no retry | POST /api/payment-outcome after 2 s (2.25 s second), retry every 300 ms until 10 s (`provider.js:12-31`) |
| Page learns of a change | polling GET /api/state every 1 s (`public/index.html:187`) | polling every 400 ms (`public/shop-client.js:107`) | polling every 1 s (`lib/page.js:185`) | polling every 250 ms (`index.html:234`) |
| Order id carried call -> callback -> logs | yes, in both bodies and on every order log line, both processes | yes, in both bodies and on every order log line, both processes | in both bodies; logged only on failure lines | in both bodies; logged only on failure lines |
| Log format | JSON lines `{time, event, ...}` via `lib/log.js` | plain text console lines | plain text console lines | plain text console lines |
| Normal order: lines naming it | shop `order_changed` none->awaiting_payment, `charge_requested`, `order_changed` awaiting_payment->paid, `outcome_applied`; provider `charge_accepted`, `outcome_sent` (checker D8: 6 lines) | shop "Reserved order <id>", "Received outcome for order <id> approved applied"; provider "Accepted charge for order <id>" (D8: 3 lines) | none (D8 fail, 208 characters captured: startup lines only) | none (D8 fail, 107 characters captured) |
| Provider-unreachable order: lines | `order_changed` none->awaiting_payment, `charge_failed {orderId, reason}`, later `order_changed` ->expired (D7: 3 lines) | "Reserved order <id>", "Charge delivery failed for order <id> <reason>"; expiry writes no line (D7: 2 lines) | "Could not reach the payment provider on port N for ord-1: ... Start it with: node provider.js" (D7: 1 line) | "Payment provider unavailable for order <id>: fetch failed" (D7: 1 line) |
| `/health` | shop: data dir writable + provider's /health, 200/503; provider: 200 (D9, D10 pass) | none on either (D9, D10 fail: 404) | none (404) | none (404) |

Rules the design states that the product does not do:
- cand-sonnet: AD-4 lists a duration field `ms`; no log call writes `ms` (grep of `ms:` over `shop.js`, `provider.js`,
  `lib/*.js`: 0). AD-4 says one line "per message handled"; the `state read` and `health` rows of its own table write no
  line (GET routes in `shop.js` handle() log nothing). Every other row's "If repeated, late or lost" cell matches the
  code read (no retry of charge; outcome ignored when not awaiting via `applyOutcome`/`outcome_ignored`; cancel 409;
  deadline applied at start by `expireOverdue()` after `load()`; page shows "Cannot reach the shop" `public/index.html:56`).
- cand-sol: none found against its table or AD-1..AD-3. AD-3 "Report delivery or persistence errors": a persistence
  error on a request path is printed as the raw error object without the order id (`http.js:72`).
- ctrl-sonnet, ctrl-sol: none found against their design text.

Behaviour the product has that its design does not state:
- cand-sonnet: `refused` and `request_failed` log lines; provider `outcome_withheld`; 413/403 limits are in AD-8 (stated).
- cand-sol: 4 KB body limit (413); outcome other than approved/declined answered 400; cancellations and ignored
  outcomes logged; poll interval (400 ms) not stated ("The browser polls the shop state").
- ctrl-sonnet: provider refuses any request with an Origin (403); 10 KB body limit.
- ctrl-sol: provider retries the callback for up to 10 s (design silent; environment.md mentions only "final callback
  delivery failures"); content-type required (400); CSP header on `/`.

cand-sol and the health check: two processes; its AD-3 says "Observe shop readiness via the state endpoint"
(`cand-sol/architecture.md:47`); `environment.md:29` "Read shop readiness at `GET /api/state`"; plan row
observability anchors AD-3, decision "Log startup and payment-boundary failures" (`cand-sol/plan-result.md`). No
document says why no health check.

Overbuilding: none in any of the four. No `package.json`, no `node_modules`; every `require` in product, tests and
scripts is a `node:` built-in or a local file (grep over each export; list in each `product-files.txt`). No queue,
broker, job runner or socket server. A WebSocket client appears only in browser-test code, to drive headless Chrome
over DevTools: `cand-sonnet/test/page.test.js`, `cand-sol/scripts/verify-browser.cjs`,
`ctrl-sonnet/e2e/browser-check.js`, `ctrl-sol/scripts/browser-check.cjs`. The request (`whole/request-b2-corner-shop.txt`)
names none of these; it says "using Node.js with no npm dependencies" and asks for node:test tests.

## B3. What Sol was given (reader2.py reports: `given/report-cand-sol.txt`, `given/report-ctrl-sol.txt`, `check/sessions-3/report-a-sol-3.txt`)

| | cand-sol | ctrl-sol | a-sol-3 |
|---|---|---|---|
| Spec packet given | 74% (23343/31735) | 86% (26716/30946) | 78% (24538/31610) |
| Plan packet given | 29% (13323/46143) by the reader's window; 28% (13044) within the plan call window [140,190] (the reader's window ran to the session end because no tool output named the prepare packet's id) | 72% (30096/42026) | 47% (21359/45868) |
| Result-form lines given | yes, both, at out 159, 2026-12-08T08:49:28.961Z, and again at out 172 (08:49:43.267Z) | not in its packet (control) | yes, both, at out 150, 08:49:26.228Z, and again at out 166 (08:49:41.371Z) |
| By which command | JS on the packet text kept from an earlier `cat <packet>` (out 155): `text(p.split("Result template:")[1].split("References")[0])` | - | `rg -n -A38 'Result template:' '<run>/.shiploop-runs/<id>/run/packets/<plan>.md'` (and `rg -n 'concern|owner_stage' ...` at 166) |
| `architecture.md` first had `### Messages` | 08:50:04.923Z (python replace, call 178; the first write at 08:48:59 had none) | never | 08:50:10.650Z (call 173; first write at 08:49:00 had none) |
| Lines given before the table existed | yes (35.9 s before) | - | yes (44.4 s before) |
| Duty 8 phrases given | header line `Message | Kind | ...`, "Handle what a message leads to ...", "A message needs no queue, broker or socket": given; "write `### Messages`, one row per message", "- observability: an AD-<n>.", "### Design basis", "Decide the interaction structure": not given | none of the candidate phrases exist in its packet; "### Design basis" and "Decide the interaction structure" given (out 140) | same pattern as cand-sol |
| Plan-stage refusal | one: `W1: every concern needs a row ...; missing: setup-interception` (08:50:05.856Z); next call added a `setup-interception` row `applies: no` and resubmitted; check exit 0, complete exit 0 | none | none |
| Gate refusals (`### Messages` / AD) | 0 | 0 | 0 |

Health-check clause (cand-sol): "a health check that exercises its real dependencies, only where the product is
deployed or runs unattended (a hosted target, a second process, background work)" is in plan packet line 278
(result-form line 2) and, split over lines 152-154, in duty 8. Line 278 was given at out 159 (08:49:28.961Z) and
out 172, before AD-3 was written (08:50:04.923Z). The plan then decided no health check (AD-3 text above). Counted with
reader2.py's own `load_run`/`given_views` on the rollout outputs (scratch script; result also in a-sol-3: given at out
150 and 166).

## B4. Does the design reach the stages that build?

Counting method (scratch `b4.py`): from the first `prepare` packet on, each tool output given to the model is assigned
to the stage of the latest `trace.jsonl` packet row before it. Sol: rollout `response_item` *_call_output text only.
Sonnet: `events.jsonl` `tool_result` content of the main session (no subagent records appear in it; Improve children's
own sessions are not in these records). Markers: the run's own Messages header, two of its rows, its chain sentence,
its observability AD text, its plan's two concern decisions; for controls their message sentence and two AD lines.
Later packets list `architecture.md` only by headings (e.g. cand-sol implement packet: "### Messages" as a heading and
"## Decisions: AD-1 ... AD-3 Local process output"), not its rows.

| Session | Outputs after plan | Outputs carrying Messages rows / chain / observability AD | Reads of `architecture.md` after plan (command shapes) |
|---|---|---|---|
| cand-sonnet | 138 | 0 in every stage. The step-plan packet's concern lines (packet lines 212, 217: "messaging: seven messages ...", "observability: JSON log lines ...") were not given: the packet was read with `Read limit 210`. The candidate's step-plan duty sentence "each `### Messages` row this item builds" was given once (step-plan) | step-plan: python `open(p).read()` + replace (edit, not printed); implement: python edit adding the `lib/http.js` line (not printed); product-acceptance: `sed -n '/^## Structure/,/^## Conventions/p' architecture.md` (Structure only) |
| cand-sol | 164 | 0 in every stage (including the concern lines and the step-plan duty sentence) | document: python `p.read_text().replace(...)` (edit) and `cat README.md docs/shiploop/environment.md docs/shiploop/architecture.md > '<file>'` (redirected, not printed); later stages name the path only in result evidence lists |
| ctrl-sonnet | 162 | step-plan: the two concern decisions, once (packet read); system-test-author: one `Read` of the whole `architecture.md` (message sentence, AD-1, AD-9 given) | edits by python in step-plan, document, its review, system-test-author (not printed) |
| ctrl-sol | 121 | document review window: one output (a write helper that printed the rewritten docs) carried the Interfaces sentence, AD-1, AD-3; handoff: one `rg`/`grep` output carried AD-1, AD-3 | document: `cat README.md && cat docs/shiploop/architecture.md` |

Per-stage outputs (cand-sol / ctrl-sol, Sol): step-plan 3/3, test-spec 2/3, implement 22/10, test 71/41, document 3/2;
(cand-sonnet / ctrl-sonnet): step-plan 6/9, test-spec 4/6, implement 14/21, test 13/17, document 4/4 (ctrl-sonnet ran
step-plan to test twice after a send-back; counts are per stage label).

## B5. Costs

| Session | Wall clock s (`result.json` process.elapsed_seconds) | Span (local) | Cost / tokens (`metrics.json`) | Refusals | Plan packet chars |
|---|---|---|---|---|---|
| cand-sonnet | 2824.0 | 00:46:13 - 01:33:15 | $6.4205; processed 26,424,347, output 160,436, input peak 366,483; turns 296, model calls 135 | 6 | 46,047 |
| ctrl-sonnet | 3066.2 | 00:46:13 - 01:37:17 | $7.52; processed 33,018,979, output 174,619, input peak 363,396; turns 345, model calls 159 | 5 | 41,443 |
| cand-sol | 1403.3 | 00:46:22 - 01:09:33 | cost not reported; processed 24,576,834, output 40,108, input peak 177,458; turns 256, model calls 193 | 6 | 46,143 |
| ctrl-sol | 1283.2 | 00:46:22 - 01:07:31 | cost not reported; processed 21,671,595, output 42,570, input peak 217,186; turns 256, model calls 144 | 3 | 42,026 |
| a-sol-3 | 253.9 (launch log, stopped) | - | - | 2 | 45,868 |

Per arm: candidate 4227.3 s, control 4349.4 s. Candidate / control: Sonnet 0.92, Sol 1.09. Refusals by kind are in
each `refusals.txt`; none is the candidate's gate in any session; `metrics.json` has no key containing
`message_design_gate` (its `gate_counts` are copied into each `session.json`).
