# E2E round of 2026-12-08 (message-design candidate): readings of `csv-sol`, `csv-sonnet`, `ul-sol`

Read 2026-12-08 07:40 to 07:50 PST, after the three runs ended (07:38:20, 07:41:01, 07:39:27). `ul-sonnet` was still
running and is not read here. Facts with sources; no judgement on release. Paths are relative to `runs/` unless they
start with `<run>` (a run folder under `~/e2e-runs/d20261208-msgdesign-round/`). Rollouts and transcripts are not
copied; what was taken from them was counted by the scratch scripts named at the end.

All three: `local_head` ef2f6d404b6d57003beaefc9966a9273819d3024 (the registration commit), plugin sha 1e7c9763f88a
(the same as yesterday's candidate arm), ShipLoop 2.28.0, source `checkout` (each `session.json`). The three ran at
the same time; the harness logged load 83.12 at start and the overlap (`<run>.launch-log.txt`, `environment` lines).

## 1. Verdicts

| | csv-sol | csv-sonnet | ul-sol |
|---|---|---|---|
| invoked, plugin, process, shiploop, committed | PASS each | PASS each | PASS each |
| checks | 5 of 5 (`csv_report.py` unit, totals, invalid, missing, empty) | 5 of 5 (same) | 3 of 3 (`base_tests.py` suite, pristine; `serve.py` HTTP) |
| held-out acceptance | none declared | none declared | 11 of 11 (all ids in `ul-sol/session.json` `acceptance`) |
| harness outcome line | `outcome   PASS  every verdict passed` | same | same |

Source: `<label>/session.json` `verdicts` (from `result.json`), and the launch log's block beginning
`PASS  shiploop e2e case=...`.

## 2. The message-design gate

No refusal of the gate in any run (`<label>/refusals.txt`: 0 lines match `GATE_SIGNATURES["message_design_gate"]`;
`metrics.json` `gate_counts` has no such key in any run). Every refusal is listed in `<label>/refusals.txt`: csv-sol 2,
csv-sonnet 5, ul-sol 4.

The two csv-sol refusals at plan are the W1 concern-row rules, not the gate:

1. 15:31:11Z `W1: a concern that does not apply is {id, applies: no, reason} (messaging)`. Submitted: `concerns.W1`
   held two rows only, `messaging` then `observability`, each `{id, applies: "no", decision, owner_stage: "step-plan"}`
   (a `decision` where the rule wants `reason`, and an `owner_stage`).
2. 15:31:17Z `W1: every concern needs a row (applies yes or no); missing: ui, api, state, migrate-before, migrate-after,
   switchover, concurrency, platform-services, scale, security, config, setup-interception, performance,
   accessibility`. Submitted: the same two rows rewritten to `{id, applies, reason}`. (The harness's `failed` line and
   `metrics.json` `shiploop_failures` cut this text after "perf"; `trace.jsonl` holds it whole.)
3. 15:31:25Z the check passed: the model added the fourteen missing rows as `applies: "no"` with a one-line reason each.

Source: the model-written inputs of rollout calls #161, #167, #174 and the inbox file it printed before each rewrite
(read by `<scratch>/round-read/plansub.py`; not copied). Both rules are byte-identical without the candidate:
`canonical_plan`, `check_plan`, `_need` and `_text` in `skills/shiploop/scripts/shiploop_concerns.py` are equal on
`msgdesign-control-da5402` (46ef5a2113838236b47976ee86cd31b15373a021) and in the worktree (AST source segments compared).
What the model had been given just before (`csv-sol/given.txt`): one output (#154, 15:30:50Z) printed the result
template, whose one example row is `{"anchor", "applies": "yes", "decision", "id": "ui", "owner_stage"}`, and the two
`concerns` lines (packet lines 277 and 278), which name only `messaging` and `observability`. Plan duty 3's sentence
asking for a row for every one of the sixteen concerns, and the `{id, applies: "no", reason}` shape, were not printed
(packet lines 57-60; line 59 reached the model only inside refusal 2). The first submission holds exactly the two
concerns the printed lines name, in the example row's keys. The record shows that sequence; it does not show why
(no message or reasoning item in the rollout between #154 and #161). Cost: 14 s from the first check to the accepted one.

## 3. The plan's two rows and the design document

| | messaging | observability | `### Messages` in architecture.md | observability decision |
|---|---|---|---|---|
| csv-sol | no: "Foreground process reads local files and writes stdout/stderr. No cross-service messages." | no: "Contractual CLI diagnostics cover read and row errors. There is no deployed or long-lived runtime." | none | none; environment.md: "Observability in place: none found" |
| csv-sonnet | no: "one in-process run; no messages between parties" | yes, anchor `AD-3`, decision "stderr lines and exit code", owner step-plan | none | AD-3: "observability is the CLI's own stderr lines and exit code (spec NFR-1); no logging framework" (`architecture.md:22`) |
| ul-sol | yes, anchor `KNOWLEDGE/architecture.md ### Messages`, "Handle the query and response in the original HTTP request." | yes, anchor `AD-2`, "Reuse the startup log and describe validation errors in the response." | yes, `architecture.md:32-37`, exact header, 2 rows | AD-2 (`architecture.md:43-45`): keep the listener message, explain rejected parameters in the JSON error; "A new logging pipeline would extend the scope" |

Source: `<label>/plan-result.md` (`result.concerns.W1`, 16 rows each) and `<label>/architecture.md`.

ul-sol's table: rows `GET /users | Request | Client -> server | HTTP | R-1, R-2 | Ordered array or pagination envelope
returned, or validation error | An independent read can be retried` and `GET /users/:id | Request | Client -> server |
HTTP | R-3 | Existing user or 404 | ...`. Every cell is filled, and each matches the delivered `src/server.js` (the
list route answers an array, an envelope or a 400 JSON error; the detail route a user or 404). It was written in one
append (rollout call #197, 15:31:58Z) together with AD-2, and the first plan check passed (15:32:00Z): no refusal, no
rewrite of the table; a later edit (15:36:15Z) changed only AD-1's wording. The append put `## Structure` a second
time and AD-2 under `## Conventions`, not `## Decisions`; the gate accepted it because it looks for the entry anywhere.

## 4. Built beyond the request

csv-report (both): no listener or socket, health command, queue, thread or background work, logging import or log
file, environment reading, or import outside the standard library; `argparse` with one positional `files` and no
option flags (argparse's own `-h` only). Files: csv-sol `report.py`, `test_report.py`, the three documents;
csv-sonnet the same plus `.gitignore` and `README.md`. Run on a two-row valid CSV (exported delivered commit, new
scratch folder): both exit 0, stderr empty. On a file with one negative `units` row: both exit 2, one stderr line
(`onebad.csv:3: units must be a non-negative integer`; `onebad.csv:3: negative units`), stdout the one valid row.
Source: `<scratch>/round-read/csvrun.py` output; `<label>/product-files.txt`.

user-listing (ul-sol): `package.json` unchanged (no dependencies before or after; not in the diff). Routes before and
after: `GET /users`, `GET /users/:id`, everything else 404; no new path. Logging calls in `src/`: one before, one
after, the same line (`console.log(\`listening on ${port}\`)`); no new logging module, file or mechanism. Changed:
`src/server.js`, `src/paginate.js` (page count rounded up), `README.md`; added `test/users-list.test.js` and the three
documents. The delivery left the logging alone, as AD-2 said. Source: `<scratch>/round-read/ulcheck.py`,
`ul-sol/product-files.txt`.

## 5. Time, cost, packet

| | wall s | plan stage s | output tokens | cost | plan packet chars |
|---|---|---|---|---|---|
| csv-sol | 647.2 | 53.0 | 18,704 | not reported | 44,940 |
| csv-sonnet | 805.9 | 45.0 | 84,828 | $4.968 | 44,627 |
| ul-sol | 714.0 | 57.0 | 21,939 | not reported | 45,358 |

Source: `session.json` (`result.json` process seconds; `metrics.json` stages, tokens, cost). Yesterday on Sol medium
without the candidate: csv-report 768.4 s, user-listing 645.9 s (`test/shiploop_e2e/LEARNINGS.md`); their per-stage
seconds are not recorded there.

## Seen on the way (not the candidate's)

- The harness counts the two W1 refusals as gate `other`: `GATE_SIGNATURES["concerns_gate"]` matches neither text.
- csv-sonnet compacted once (`events.jsonl` `compact_boundary`, auto, 15:39:53Z); the harness says "compactions not
  measured". Its seven Task subagents (test, review, release-verify, handoff) left no tool calls in the run folder.
- ul-sol: `complete` refused at release-check (no `return-plan.md`) and at handoff (unverified restated).
- Journal 12.2 says the existing project's design documents are there before the plan: the base commit has no
  `docs/shiploop/`; the run wrote all three (architecture.md first committed after test-strategy).
- No session read `shiploop_concerns.py`, `metrics.py` or the journal (scan of every tool-call input:
  `<scratch>/round-read/sourcereads.py`).

## Scripts (in `<scratch>/round-read/`)

`collect.py <label>` (documents, plan result, refusals, product files, session.json), `given.py <label>` (Codex
only; uses `reader/reader2.py`, copied unchanged), `plansub.py <rollout> <ords>`, `csvrun.py <label>`,
`ulcheck.py <label>`, `sourcereads.py <label>`. All run with `python3 -I -B`.

## Added: `ul-sonnet` (the fourth run)

Added by the main session at about 07:55 PST after the run ended (07:52:57), from the same scripts
(`collect.py ul-sonnet`, `ulcheck.py ul-sonnet`, `sourcereads.py ul-sonnet`) and the launch log. Same `local_head`
and plugin sha as the three above. It ran alone (started 07:41:30, after `csv-sonnet` and `ul-sol` had ended).

1. **Verdicts.** `outcome   PASS  every verdict passed`; checks 3 of 3 (`suite node-base`, `pristine node-base`, the
   HTTP check); `quality   held-out 11 of 11 pass; held-out names in the host's events: 0`
   (`<run>.launch-log.txt`).
2. **The gate.** No refusal of the message-design gate (`ul-sonnet/refusals.txt`: 3 refusals, 0 the gate's;
   `metrics.json` `gate_counts`: `expectations_gate` 1, `other` 2). The three: a step path (`README.md`) with no
   expectation listing it; a test case's `mock` without `simulates` and `plays`; `complete` at release-check with no
   `return-plan.md`. None is at the plan stage.
3. **The two rows.** `messaging`: `applies: yes`, anchor `architecture.md ### Messages`, decision "request/response
   only". `observability`: `applies: yes`, anchor `architecture.md AD-2`, decision "startup line and error body
   only" (`ul-sonnet/plan-result.md`). `architecture.md` has `### Messages` under `## Interfaces and boundaries` with
   the exact header and two rows (`GET /users`, `GET /users/:id`), every cell filled, and under `## Decisions`:
   "AD-2 (accepted): observability stays the startup line plus the `error` body of a 400; why: NFR-1, none exists,
   none requested; alternative: request logging."
4. **Built beyond the request.** Nothing. `package.json`: no dependencies before or after. Routes before and after:
   `GET /users` and `GET /users/:id` only. Logging calls in `src/`: 1 before, 1 after, the same start-up
   `console.log`. Files changed against the base: `README.md`, `src/paginate.js`, `src/server.js`, three new test
   files and the three documents (`ul-sonnet/product-files.txt`). The delivery left the project's logging alone, as
   its AD-2 says.
5. **Time, cost, packet.** 650.7 s in all, plan stage 46.0 s, $4.6662, 74,773 output tokens, plan packet 45,745
   characters (`ul-sonnet/session.json`).

No tool-call input of the session read `shiploop_concerns.py`, `metrics.py`, the journal or any ShipLoop script
source (140 inputs scanned).
