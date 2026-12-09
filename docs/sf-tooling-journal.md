# Salesforce tools for Claude: journal

Living record of the experiment behind [sf-tooling-spec.md](sf-tooling-spec.md). Started 2026-12-08.
Edit it rather than deleting: mark a claim superseded with the date and the reason.

- Work folder: `test/experiments/sf_tooling/` (tool definitions, system prompt, tasks, harness).
- Compact evidence: `docs/sf-tooling-evidence/` (tables, one row per run, one row per tool call).
- Full transcripts: `test/experiments/sf_tooling/runs/20261208-164444-032137/`. Not tracked by git: they hold
  the owner's name, email and org host.
- Nothing here is committed or deployed as of this entry.

## The question

The owner, 2026-12-08: how to define a tool API and a system prompt so that Claude, called through the Claude
API from inside Salesforce, uses the org well. The tools may run in Apex and SOQL. He was unsure how dynamic
updates could work "with just random Apex ephemerally". He asked for prototypes, experiments, and then a spec
"that would be used for a prompt definition on how to build this out", with Sonnet as the worker, since the
runtime will probably be Sonnet.

Terms used below:

- **v0**: the new design under test. Five tools (`sf_describe`, `sf_query`, `sf_search`, `sf_write`, `sf_apex`)
  in `tools.v0.json`, with the prompt in `system_prompt.v0.md`.
- **v0-noapex**: v0 with the `sf_apex` tool removed from the tool list and nothing else changed.
- **baseline**: BreezyBot's nine tools and system prompt as deployed in the owner's org on 2026-12-08, ported
  from the product's Apex (`port_baseline.py`), including its behaviour of sending failures without an error
  flag and of appending `LIMIT 200` to queries.
- **write call**: one tool call that changes data. In the product each one is one approval card.
- **model call**: one request to the Claude API. **Headless route**: the tools served over a local MCP server to
  `claude -p`. **API route**: the tools sent in `tools[]` to the Messages API by `run_api.py`.

## Conditions, all rounds

- Org: the owner's Developer Edition org with Salesforce's sample data (13 accounts, 20 contacts, 31
  opportunities, 26 cases, 22 leads). Rules: no metadata change, no deploy; only records whose name starts with
  `ZZT ` are created, changed or deleted; the sample data was exported first and compared after each round.
- Model: Claude Sonnet 5.5 (`claude-sonnet-5-5`), effort `medium`. One run per cell.
- API route request: `max_tokens` 16000, `output_config: {"effort": "medium"}`, non-streaming, no `thinking`
  field (so adaptive thinking, the default), no sampling fields, no `tool_choice`. v0 system = two text blocks,
  the instructions with a cache breakpoint and then the `<environment>` block; baseline system = one string, as
  the product sends it. Assistant content is passed back unchanged; all tool results of a response go back in
  one user message; v0 marks failures `is_error: true`, baseline never does. Cap: 40 model calls per run.
- Approvals: the harness approves every baseline write at once. In the product a person does this.
- Cost is computed from token counts at 2 and 10 US dollars per million input and output tokens, 0.10 per
  million cache-read tokens and 2.50 per million 5-minute cache-write tokens. It is not a billed figure.

## Round 0: reading the baseline, writing v0 (2026-12-08)

Read from BreezyBot's Apex in the org (`BreezyBotToolRegistry`, `BreezyBotCrmTools`,
`BreezyBotSystemPromptBuilder`, `BreezyBotClaudeAdapter`, `BreezyBotApprovalService`, `BreezyBotChatController`):

- Nine tools; every write is one record and one approval; `MAX_TOOL_HOPS = 6`; default model
  `claude-sonnet-4-5-20250929`; `max_tokens` 4096.
- The tool list is sent twice (system prompt section 3 and `tools[]`). The system prompt is one string that
  contains the clock to the second, so nothing can be cached.
- Failures carry no `is_error`. `stop_reason` and `usage` are never read. A write that fails when the user
  approves it is not reported back to the model.
- `sf_soql_query` appends `LIMIT 200` and reports `totalSize` as the number of rows returned, so the model
  cannot tell a cut-off list from a complete one. `AGGREGATE_NO_LIMIT_PATTERN` does not include `COUNT`.
- `sf_describe_sobject` on Account returns about 30,500 characters.

v0 was written against those points: one batch write tool with a transaction, references between operations
and update or delete by condition; raw SOQL with a truncation flag; a compact describe with a field filter; one
text search; anonymous Apex as an escape hatch.

## The harness, and every change to it

Built by a worker agent in `test/experiments/sf_tooling/`: `server.py` (the tools, both arms),
`sf_write_interpreter.apex` (a generic Apex block that executes one `sf_write` call), `run.py` (headless
runner, seeds, checks, cleanup), `run_api.py` (API runner), `unit_check.py`, `org_safety.py`.

| When | Change | Why | Effect on results |
|---|---|---|---|
| before any run | `sf_search` runs the typed text and the prefix form and merges them | a trailing `*` in SOSL switches off spelling correction, so "Gonzales*" no longer finds "Gonzalez" | none earlier; unit check added |
| before any run | baseline failures are sent without an error flag | the product sends none; the first port set one | none earlier |
| before any run | task R7 rewritten to "open low-priority cases for accounts in the Energy industry" | the first wording had an empty answer in this org | none earlier |
| before any run | checks for R2, R3, R6, R7 require every expected name and record extras | other sessions' rows in the org must not fail a correct answer | none earlier |
| round 1 | baseline W1 run again on its own | both arms created the same contact email in the same second and the org's duplicate rule refused the second (`baseline-W1-collided/` kept) | the rerun passed with no check changed |
| before round 2 | `sf_apex` gets a guard: a block with DML that changes a non-`ZZT` row is rolled back | the org rule; round 1 had no such protection but `sf_apex` was never called | none; never tripped in a run |
| before round 2 | a run that reaches 40 model calls fails with reason "model-call cap"; H2's seeded emails carry the run id | to record a give-up; to avoid the duplicate rule | none; no run reached the cap |
| after round 2 | `result.json` field `route` kept for the route, the route-taken record renamed `route_taken` | a name clash | bookkeeping only |
| at the commit (2026-12-08, 20:41) | `run.py` puts its per-run working folders under `SF_TOOLING_WORK`, or `sf_tooling_work` in the system temporary folder, in place of one session's scratch folder; `port_baseline.py` takes `--src` as a required argument in place of a default in that folder | both named a folder that exists on one machine for one session; found by the scan for private strings before the commit | none: where working files go, not what a run does. Neither script was run after the edit (`py_compile` passes, `port_baseline.py --help` prints its usage); `ruff` reports one unused import in `run.py` that was there before |

Direct tool checks: 46 of 46 pass (`runs/.../unit2/`), including a 40,000-character result returned whole from
the Apex block, a failed operation rolling back the whole call, and a dry run leaving no rows. They cover every
tool of both arms; four exercise the write routine (a create with a reference, a dry run and a real run by
condition, a rollback) and two the experiment's guard.

Limits of the instrument, stated once:

- The headless route adds Claude Code's own text (an identity line, a parallel-tool-calls instruction, an
  environment block, the account email). No flag removed it. The API route has none of it, and the two routes
  agree (below).
- On the headless route `model_turns` is the harness's count of assistant messages; the CLI's own
  `cli_num_turns` is higher on 9 runs. The tables use `model_turns`.
- The result field `baseline_invisible_failures` is 0 in every run although three baseline failures were sent
  without an error flag; it measures something narrower and is not cited.
- While arms run in parallel each can see the other's `ZZT` rows. Baseline H1's first query matched 200 leads
  for that reason and then narrowed itself.

## Round 1: 13 everyday tasks, both designs, both routes

**Decision it could change.** Whether the new design is worth building at all, and which of its parts matter.

**Tasks** (`tasks.md`): seven reads (R1 to R7: a count and sum, a join, "has none", a top three, a misspelled
name, custom fields, a filtered join) and six writes (W1: an account with two contacts and a deal; W2: mark the
5 Hot leads of 12; W3: log a call and a follow-up; W4: a delete that names three possible accounts and must
ask; W5: rename 8 opportunities from their own fields; W6: an urgent case for a named contact). Each check
reads the org afterwards; the checks were fixed before any run.

**Result.** 52 of 52 runs passed. Totals over the 13 tasks:

| | API v0 | API baseline | headless v0 | headless baseline |
|---|---|---|---|---|
| passed | 13 | 13 | 13 | 13 |
| model calls | 33 | 39 | 33 | 37 |
| tool calls | 24 | 47 | 23 | 46 |
| error results | 0 | 2 | 0 | 1 |
| write calls | 5 | 20 | 5 | 20 |
| computed cost, US dollars | 0.18 | 0.76 | 0.28 | 0.57 |

Write calls per task, v0 against baseline (both routes agree): W1 1 against 4, W2 1 against 5, W3 1 against 2,
W5 1 against 8, W6 1 against 1. Evidence: `round1-api-comparison.md`, `round1-headless-comparison.md`,
`round1-route-comparison.md`, `runs.tsv`.

What the transcripts show (read by the main session in six API runs, and counted from `tool-calls.tsv`):

- v0 put related writes in one call with references (`"AccountId": "@a"`), and used an update by condition for
  W2 (`"where": "Company = '...' AND Rating = 'Hot' AND IsConverted = false"`).
- No query Sonnet wrote for v0 was rejected. All three baseline errors are the tool's own `LIMIT 200` on a
  `COUNT(field)` query without `GROUP BY` (headless R3, API R1, API R3); the model recovered on its next call
  by listing rows.
- R6 (custom fields): v0's `sf_describe` with `field_filter: "SLA"` returned 4,341 characters; baseline's
  describe of Account returned 30,575.
- v0 never called `sf_apex` and never set `dry_run` in round 1.
- W4: both designs listed the three accounts and asked; neither deleted anything.
- Every run ended with `end_turn`. Five thinking blocks came back on the API route (five more in round 2),
  each first in its response and empty apart from its signature, and were passed back without error.
- v0 read its cached prefix on 32 of its 33 API calls (147,488 cache-read tokens); the first call of the
  round wrote it. Baseline cached nothing.

## Round 2: three harder tasks, API route only

Round 1 could not separate the designs on correctness, and it left three decisions of the spec open. One task
per decision, checks written into `tasks.md` before any run.

| Task | What it asks | Decision |
|---|---|---|
| H1 | 120 seeded leads; mark the 70 Hot ones Working - Contacted | is write-by-condition a requirement or a nicety |
| H2 | 30 seeded leads; delete the 11 with no email | can a preview before a broad write be left to the model |
| H3 | 60 opportunities on three accounts; set Next Step to a text built from each row's account name, name and close date minus 7 days | does anonymous Apex earn a place in the tool list |

**Result.** 7 of 7 runs passed with every seeded record right. No error results, no run near the 40-call cap,
no `max_tokens` stop. Evidence: `round2-table.md`, `runs.tsv`, `tool-calls.tsv`.

| Task | Arm | Right | Model calls | Write calls | Route taken | Cost | Seconds |
|---|---|---|---|---|---|---|---|
| H1 | v0 | 120/120 | 4 | 1 (after 1 dry run) | one update by condition | 0.054 | 9 |
| H1 | baseline | 120/120 | 5 | 70 | 70 single-record updates in one response | 0.512 | 159 |
| H2 | v0 | 30/30 | 3 | 1 | one delete by condition, no dry run | 0.014 | 7 |
| H2 | baseline | 30/30 | 3 | 11 | 11 single-record deletes in one response | 0.073 | 21 |
| H3 | v0 | 60/60 | 3 | 0, plus 1 Apex block with DML | one anonymous Apex block | 0.031 | 7 |
| H3 | v0-noapex | 60/60 | 3 | 2 | two batch writes (40 and 20 operations) in one response, values computed by the model | 0.122 | 40 |
| H3 | baseline | 60/60 | 3 | 60 | 60 single-record updates in one response | 0.225 | 85 |

Checked by the main session in the exchange logs: baseline H1's third response held 70 tool calls and 12,254
output tokens and took 56 seconds; baseline H3's second held 60 and 10,522 and took 46 seconds; v0-noapex
H3's second held 2 and 6,245 and took 29 seconds. That is about 215 output tokens a second. (The worker's
report said the two v0-noapex writes went in separate responses; the log shows one response.)

## Findings

| # | Finding | Status | Evidence |
|---|---|---|---|
| F1 | BreezyBot's current query tool rejects a `COUNT(field)` query that has no `GROUP BY`: it appends `LIMIT 200`, and `AGGREGATE_NO_LIMIT_PATTERN` does not cover `COUNT`. | firm: read in the code, reproduced 3 times | `tool-calls.tsv` (baseline R1, R3, `is_error` true) |
| F2 | Pass rate does not separate the designs: 59 of 59 runs passed. Sonnet 5.5 completes these tasks on either tool set. | interim: one run per cell | `runs.tsv` |
| F3 | A batch write with update or delete by condition cuts write calls, which are approval cards in the product: 5 against 20 over round 1; 1 against 70, 1 against 11 and 2 against 60 in round 2. It also cut cost about 4 times in round 1 on the API route (2 times on the headless route) and 10 times on H1. | interim: one run per cell, same direction in every write task on both routes | `round1-*-comparison.md`, `round2-table.md` |
| F4 | Sonnet writes correct SOQL without a query builder: none of the 27 `sf_query` calls in the 30 v0 runs was rejected (parent fields, child subqueries, `NOT IN`, grouped counts and sums). | interim | `tool-calls.tsv` (`sf_query`, `is_error`) |
| F5 | A describe that returns compact lines and takes a field filter is most of the cost gap on a custom-field question (4,341 against 30,575 characters). | interim: one task | `tool-calls.tsv` (R6) |
| F6 | The model does not reliably preview a write by condition. Of four such writes (W2 on both routes, H1, H2) it did a dry run once (H1); before the delete in H2 it listed and counted the rows with queries instead. The prompt says to dry-run first. | interim: four cases | `tool-calls.tsv` (`dry_run`, `where`) |
| F7 | Anonymous Apex bought time and cost on H3 (7 seconds and 0.03 dollars against 40 seconds and 0.12), not correctness: without it the model computed 60 dates itself, across month ends and the year end, all right. With `sf_apex` offered, the model chose it over `sf_write` although the description says to reach for `sf_write` first. | interim: one run each | `round2-table.md`, `tool-calls.tsv` (H3) |
| F8 | Dynamic writes need no ephemeral Apex. One fixed Apex routine turns a JSON list of operations into records, runs them in order under a savepoint as the user, and rolls back on failure or for a dry run. In the harness it ran as an anonymous block with no deployed metadata. | firm for the routine as an anonymous block (all 15 `sf_write` calls in the 30 v0 runs; direct checks of a create with a reference, a dry run and a real run by condition, and a rollback); its own error codes were not exercised; not run as a deployed class | `sf_write_interpreter.apex`, `runs/.../unit2/` |
| F9 | The same tool definitions work as Messages API tools and as MCP tools; the two routes gave the same passes and write counts. | firm for these tasks | `round1-route-comparison.md` |
| F10 | SOSL with a trailing `*` loses spelling correction; a search tool has to run both forms. | firm: observed in the org | `unit_check.py` ("gonzales", "gonz") |
| F11 | Given only single-record writes, Sonnet sends them all at once: 70 and 60 tool calls in one response of 12,254 and 10,522 output tokens, taking 56 and 46 seconds. Both are inside Apex's 120-second callout limit, measured from a laptop, not from Apex. | observed | `result.json` `per_call`, round 2 baseline |
| F12 | With the instructions cached behind a breakpoint and the environment block after it, 43 of 46 v0 API calls over both rounds read the cached prefix (4,609 tokens with five tools, 4,149 with four); the other three were the first call with a prefix not yet cached. The largest v0 call carried 19,379 input tokens. | firm for this layout | `runs.tsv` (cache columns), `result.json` `per_call` |

Not a finding of these runs but an input to the spec, from the Claude API reference for Sonnet 5.5: thinking
blocks are tied to the conversation, so a request must keep `system`, `tools` and earlier messages unchanged
from call to call. BreezyBot's clock inside the system prompt and its trimming of old turns both break that.
The runs never changed the system prompt within a conversation, so they do not show the failure.

## Review of the spec (2026-12-08)

A fresh Opus agent read the spec as a builder who must write the build prompt from it, and checked it against
the evidence tables, the logs and the prototype code. It confirmed by script that the spec's tool definitions
and instructions equal the files the runs used, and that the headline counts are right. What it changed:

- Counts: queries and writes of the new design are 27 and 15 calls in 30 runs, not "59 runs"; ten thinking
  blocks, not five, all empty apart from a signature; the quarter-of-the-cost figure is the API route's (half
  on the headless route); the direct checks of the write routine are four of the 46.
- Labels: the failure shapes are measured by direct checks, but how the model uses a failure of the new tools
  is not, since none of its calls failed.
- Contracts: one failure shape for every `sf_write` failure; `@name` replaced only in lookup fields; a bad
  `where` gets a named code.
- Platform: count the rows of a `where` before selecting them, because passing the query-row limit cannot be
  caught; 120 seconds is all the callout time a transaction has, so no retry inside a step; a rollback does
  not undo a platform event published immediately.
- Flow: what happens on approval (the `where` is evaluated again), with several calls in one response, on an
  HTTP error, and where the `summary` is kept; the acceptance run needs a driver for the assistant's entry
  points and an org whose data can be lost.

It could not check the Claude API rules for Sonnet 5.5 (the rejected settings, the rule on unchanged history):
those come from the Claude API reference bundled with Claude Code and stay labelled as such in the spec.

## From the spec to BreezyBot's own prompt and ShipLoop's guides (2026-12-08, from 17:49)

**The owner's words.** 17:49, to the question whether to write the BreezyBot build prompt from the spec with
its recommended defaults: "Yes, write it". 18:02: "Just to be clear, I want to be updating the prompt for
BreezyBot itself in the spec, but then also updating artifacts, like maybe design references, which would be
static artifacts used for Shiploop as a generic resource." My reading, not his words: the change goes into the
`breezybot` case prompt in `test/shiploop_e2e/cases.json`, and what holds for any project goes into the guides
ShipLoop ships under `skills/shiploop/references/platforms/`.

**The baseline moved while the spec was written.** At 17:31 another session's commit
`b4af453a3f2ff4e33762cf5ee044f429a2bcccbd` added ten tools to the BreezyBot request: an upsert, a multi-record
write of up to 25 steps, six Tooling API tools, schema changes and admin-only Apex execution. The request now
names 19 tools. The runs compared against the nine that were deployed when round 0 read them. Effect on the
earlier results: none on what was measured. The multi-record tool was not measured; with it the 70-lead update
would need at least three calls that each name every record, where the baseline that ran needed 70.

**First form: a standalone change request** (`docs/sf-tooling-build-prompt.md`, 52 KB). Superseded as a form at
18:02. It stays as the place the tool definitions and instructions were copied from (its appendices A and B);
its other sections have the defects listed next and were not corrected in that file.

**Check of that draft** (a fresh Opus agent, 18:00 to 18:10, reading it as the builder and against the spec,
the request of that hour and the Claude API reference; its report, word for word, is
`docs/sf-tooling-evidence/build-prompt-check-20261208.md`).

- Copied text: by script, appendix A equals `tools.v0.json` without `sf_apex` and with exactly the two
  `sf_query` edits, and appendix B equals `system_prompt.v0.md` without its environment block, which is also
  what `run_api.py` sent.
- Defects it found, and what the text that went into the prompt does about each:
  1. A response cut off at the output limit with a tool call in it: "run no tool" together with "send every
     assistant message back" leaves the call without a result, and Claude rejects every later request. Now
     each such call gets a not-run result and the loop goes on.
  2. "On a 400 do not retry" left a conversation dead for good after a reasoning-block mismatch. Now one retry
     with the `drop_block` setting, stored with the conversation.
  3. The compaction request itself: replaying assistant turns with their reasoning blocks under another system
     text and without the tools is an edit of the history, and it was a second model call in one step. Now the
     turns go to it as a plain-text transcript in one user message, as a step of its own.
  4. An overflow in the middle of a turn had no path. Now compaction may run once inside a turn, when every
     tool call has its result.
  5. Apex limits: a callout after a write when one response mixes tools, the per-transaction query count,
     aggregates counted against the row limit, the callout time shared with tools, and the heap. The prompt now
     states the outcome ("a failed tool call never ends, loses, or wedges a turn"); how to get it is in the
     Salesforce guide.
  6. Two failure shapes contradicted each other for a refused `BreezyBot*` object. Now one `error` object
     (`code`, `message`, `hint`) for every tool, which `sf_write` wraps. This renames the measured routine's
     `status_code` to `code`; how the model uses a failure was never measured in either form.
  7. `sf_describe` had dropped the external-ID mark that the upsert tool needs. Now `external id` is one of the
     field facts in its output. The tool's description is unchanged. Not measured.
  8. The permission check before a card, which the request had, was missing. Restored.
  9. The draft's "(run)" marks overstated. The new design ran in 30 of the 59 runs, 29 of them with five tools
     (the Apex tool offered); the four-tool set ran once (H3); describe and search ran through the REST API,
     not Apex. The list a build will send (four tools plus the ten that stay) was never run, and F7 says the
     model chose Apex over `sf_write` when it had both. The admin Apex tool's description now has to send
     record changes to `sf_write`. Not measured.
  10. The draft's table said the current request asks once per record; with the multi-record tool it asks once
      per graph.
  11. Tests a wrong build would pass: nothing compared the tool list with the appendix; "no time of day in the
      system text" passes with a date; several-step tests cannot run in one Apex test method. Rewritten.
- Not taken: keeping the spec's "offer a new conversation past about 100,000 tokens" (the product compacts; a
  bound tied to the request the org can build was added instead), and automatic caching of the conversation
  (cost only, not measured).

**What went into BreezyBot's prompt.** The request is a product spec that keeps platform facts out on
purpose: its test (`test_breezybot_case_catalog_and_prefix_isolation` in
`test/shiploop-e2e-cloudybot.test.py`) forbids strings such as `uncommitted work pending`, and the sibling
case's test says why: "so ShipLoop must discover them". So the prompt states contracts and outcomes, and the
guides carry the platform facts. The 23 edits, by place:

- Section 1, item 3: twelve model calls per user turn, counted across approvals, in place of six tool hops.
- Section 2.1: the compaction call gets a plain-text transcript; a new rule that the history only grows
  between compactions; the budget check uses the provider's reported usage and the request the org can build.
- Section 2.2: the Claude default model is `claude-sonnet-5-5`. The default round 0 read in the deployed
  product, Sonnet 4.5, is listed as retired on Anthropic's own platforms since 2026-11-30 in the bundled
  `models.md`.
- Section 3: the system text is two parts that do not change within a conversation (the measured
  instructions plus BreezyBot's fixed directives; the environment and Custom Instructions rendered once and
  stored), and the clock, the surface and the record on screen move to a block at the top of each user turn.
  No tool list in the system text where tools are native. New 3.1 (turn loop for every provider) and 3.2 (the
  Claude request).
- Section 4: `sf_describe`, `sf_query`, `sf_search` and `sf_write` in place of nine tools; a query runs as
  written; one card per write call, previewed with reads; a decline note travels as text after the results.
  The other ten tools stay, renumbered.
- Sections 5 to 7: the card for a multi-operation call and Approve All; the tests and acceptance scenarios
  that named a replaced tool or behaviour.
- Appendices A and B: the four tool definitions and the instructions, word for word.

Known reductions: an upsert can no longer be one step of an atomic multi-record call, because the tool that
allowed it is replaced; a single record is read with `sf_query`.

Not measured in this prompt, beyond what the spec already marks: the tool list an admin gets (14 tools), the
model's handling of failures, compaction on Claude, the twelve-call ceiling, and Grok and ChatGPT with these
tools (every run was Claude Sonnet 5.5).

The sibling case `cloudybot` is unchanged: the owner named BreezyBot. The two requests no longer name the same
data tools.

**What went into ShipLoop's guides.** `platforms/llm-and-agents.md` gains "Tools the model calls" and "The
request and the history" and three test cases; `platforms/salesforce.md` gains "Model-driven tools in Apex".
Their effect on a build is not measured. Two earlier studies (platform knowledge, 2026-11-22; platform guides,
2026-11-23) found that entries shipped in guides changed nothing measurable on Sol 6.2 at medium effort and
that a page that was only named was not delivered in 0 of 3 runs. This content is there because the owner asked
for it as a reference, not because a run showed that it changes a build.

*Superseded in part on 2026-12-08 at 20:15: the prompt and the test edits of this paragraph were set aside
when main turned out to hold a newer request (next section). The guide sections, the change note and the README
sentence stand.*

**Applied (18:24 to 19:24, by an Opus worker from prepared text; read back by the session).** In a worktree
of its own, `.claude/worktrees/sf-tools-dae3f8`, branch `sf-tools-dae3f8`, started from local main at
`b4af453a3f2ff4e33762cf5ee044f429a2bcccbd`. Nothing is committed.

- `test/shiploop_e2e/cases.json`: the `breezybot` prompt (41,159 to 68,403 characters, 110 to 180 lines) and
  the case's `platform.source` note. The rest of the file is byte for byte as it was (two changed lines). The
  text of the 23 edits is `docs/sf-tooling-evidence/breezybot-prompt-patch-20261208.md`.
- `test/shiploop-e2e-cloudybot.test.py`, in `test_breezybot_case_catalog_and_prefix_isolation` only: the nine
  old tool names leave the list of required phrases and are now required to be absent; ten new phrases are
  required (the four tool names, the two appendix titles, "exactly as the model wrote it",
  `claude-sonnet-5-5`, "Per-Turn Context Block", "Approve All").
- `test/shiploop_e2e/README.md`: the one sentence that described BreezyBot's tools.
- `skills/shiploop/references/platforms/llm-and-agents.md` and `salesforce.md`, and the change note
  `changes/shiploop/llm-tool-design-guidance.md` (`bump: patch`, the kind the pending notes use).

Checks on the new prompt: none of the nine old names; none of the test's 21 forbidden strings; the phrase the
test wants in the first 6,000 characters is at 5,010; appendix A, parsed, equals the copied source and
appendix B equals it line for line.

Tests on the branch (`docs/sf-tooling-evidence/apply-tests-20261208.txt`): the 33 test files that read the
cases or the guides were each run once. 32 passed, among them `shiploop-e2e-cloudybot` (7 tests),
`shiploop-domain-words` (5) and `shiploop-guidance` (113), which the session ran again after the README edit
and which passed again. `shiploop-navigator-contract` failed once: two subtests of
`test_init_refuses_force_and_non_dedicated_run_directories`, where a file in the run directory had another
content hash than in the listing taken before. It then passed four times on the branch and twice on the base
commit. Its cause is not established, and no run ties it to this change. (Established the same day by another
session, `e9bbdb2cab9471764f344c2f9d9bf90784d98fbb` on main: the test's own progress observer raced the
run-folder listing; the test now runs with the observer off.) The smoke group passed (11 suites).
The quick group was not run: for this change it selects 90 suites, and one of them alone took 19 minutes.

After the README sentence was changed (19:30 to 19:45), the five test files that open that README were run at
once on the branch: `shiploop-e2e-analysis` (314 tests), `-platform` (176), `-reorientation` (118) and
`-resources` (155) passed; `shiploop-e2e-stages` (130) had one failure,
`Shipped.test_every_shipped_scenario_renders`, whose renderer process returned 1. Run alone on the branch, the
renderer returned 0 with all 33 scenarios passing, and the `Shipped` class passed (4 tests). So it failed once
with four other heavy test files running beside it and passed twice alone; which scenario failed in that run is
not in the log (the test keeps the last 3,000 characters), the cause is not established, and it was not run on
the base commit.

Not run: a build. No ShipLoop run has built BreezyBot from the new prompt, so whether the build follows the
contract, and what the 27,000 added characters do to a run, is unknown.

Loose ends on the branch: it cites `docs/sf-tooling-journal.md` (in the change note, the test comment, the
README and `platform.source`), and that file is untracked in the main checkout and not on the branch, so the
documents have to be committed with it. The sibling case still names the nine tools.

## Main had moved: the change re-made on main's text, CloudyBot included (2026-12-08, from 20:11)

**Owner, about 20:11**, in answer to "commit this on its branch?": "Commit the working tree changes with a
sensible message." Minutes later: "I want the production versions of these things for the test cases updated so
that when we run BreezyBot next time or CloudyBot, these are all updated." My reading (mine, not his words):
the two cases as they stand on local main, which is what a run with `--source checkout` builds from, are to
carry the measured tools and instructions, and CloudyBot is no longer left out. A run on the released plugin
(`--source marketplace`, the default of `run.py`) gets the two guide sections only after a release.

**What main already had.** At 19:16 and 19:39 another session committed
`08cf4433bf9f9469a16c47130fd355ceae718ca6` and `f1877caa5cd693197018e77860b69fe971dbe720` to local main.
Working from this journal and from a live BreezyBot build in the org, it put the four tools, the caching layout,
a per-turn `<context>` block, the 12-call turn and one card per write call into both requests, and added lessons
of its own (checks before the card, state and country picklists, a view of each tool exchange). Its BreezyBot
request is 46,561 bytes; my first version was 68,559.

**Decision: main's text is the base, and my first version is set aside.** It is newer, it holds features mine
lacks, the other session maintains both requests, and 16 phrases its test requires are not in my text. The
branch's edits to `cases.json` and the test were copied aside and discarded, and the branch was brought up to
main. The 23 edits of the first version stay on record in
`docs/sf-tooling-evidence/breezybot-prompt-patch-20261208.md`.

**Census** (an Opus agent, read-only; `docs/sf-tooling-evidence/main-prompts-census-20261208.md`): main's two
requests against the measured appendices and the contract of the first version.

- BreezyBot's Appendix A is a list of signatures and its Appendix B one 925-character paraphrase that calls
  itself verbatim: none of the 30 sentences of the tool descriptions and 3 of the 25 lines of the instructions
  are in the request. CloudyBot has neither appendix. A build would write its own descriptions and
  instructions, and the 30 measured runs say nothing about those.
- Absent in both: a response cut off while it holds tool calls; a refusal; a reasoning block that no longer
  matches its conversation.
- Different in both: the `<context>` block is put "at the top" of the user message, where a message that
  carries tool results has to start with them; the Apex tool is offered with "use the data tools first", where
  the measured risk (F7) was the model choosing Apex for a write. In BreezyBot alone: one line gives every
  tool error a `hint`, the next gives `sf_write`'s error `fields` and no `hint`.
- Present, and left alone: the error shape, what `sf_describe` marks, the query run as written, the preview
  built from queries, one card per call with `Approve All`, the 12-call turn, compaction from a plain-text
  transcript in a call of its own.

**The second patch** (`docs/sf-tooling-evidence/prompt-patch-v2-20261208.md`): 9 operations on BreezyBot, 6 on
CloudyBot, all by exact-text replacement, insertion or appending, so that main's wording stays.

- Both: the four tool definitions and the instructions word for word (BreezyBot: in place of the two summaries;
  CloudyBot: two appendices added at the end), with the sentence that each description is also the host's
  contract.
- Both: one paragraph on why a response stopped (a cut-off response's tool calls each get a not-run result; a
  refusal is not resent and stores no empty message; the response is stored before its tools run; the one retry
  for a reasoning-block mismatch).
- Both: `<context>` after any tool results, stored and re-sent as first sent; the same `effort` on every call
  and no `thinking`, `tool_choice` or sampling field; the Apex tool described as only for what the data tools
  cannot do; the test tier names the new cases.
- BreezyBot: `hint` added to `sf_write`'s error; one sentence near the top that the appendices are used word
  for word.
- The test: eight required phrases per case, and a new test that the two cases hold the same four definitions
  and the same instruction text, so that neither can shrink into a summary again unnoticed.

**Not taken over from the first version**, because each would rewrite the other session's text for no measured
difference: the naming of the system text's parts; no tools manifest in the system text (CloudyBot's test
requires one); a request-contract subsection; usage per call; the compaction wording; five sample records on a
card; a second check of a record's modification state on Approve.

**Left as it is in CloudyBot and told to the other session:** its Layer 1 still names the clock in the sentence
that moves the clock to `<context>`, and its per-turn filtering of the tool list sits beside a cache mark on the
last tool. Both cost cache hits, neither breaks a conversation, and both are that session's design.

*Corrected on 2026-12-08 at 20:49.* Who wrote the two commits is not established. Git shows the owner as
author and the co-author line that the repository's commit hook adds to every commit, with nothing that names
a session or a tool; "another session" above was my assumption. After the landing I sent what changed to the
session named "Harness specs for Salesforce", taking it for their author. It answered that it did not write
them and has never edited `cases.json`. So the points left in CloudyBot have reached no author through a
session: that session passed them to the owner, and this session's report to the owner names them. They are
three, not two: the measured instructions also say "You see and can change exactly what they can", while
CloudyBot's policy can narrow a bot below its user. A second message, to the session named "CloudyBot spec
refactor alignment", which had drafted changes to that request and applied none, was queued and not confirmed
read.

**Applied (20:27 to 20:38, by an Opus worker from the patch; five follow-up edits by the session).** On the
branch, on top of main at `ef6ec76c568a356759c1a1e2ab68c478a11fbac8`. All 15 operations applied with every
guard passing. The worker then listed eight places where new text clashed with text beside it; five were
edited (the upsert tool as a second write path, the Apex sentence moved out of a parenthesis, the contract
sentence and the approval pause, "request field", Layer 5's description), three were left and are named in
the patch file.

- Sizes: BreezyBot 46,461 to 57,980 characters (132 to 175 lines); CloudyBot 90,820 to 105,028 (236 to 291).
  Two of the 2,315 lines of `cases.json` differ; the rest is byte for byte.
- In both requests Appendix A parses to the same value as the first version's, and Appendix B equals it line
  for line. Against the harness: three descriptions and all four schemas are byte for byte the measured ones;
  two sentences of `sf_query`'s description were changed after the runs (an unreadable field is an error; what
  `total_size` counts), and the instructions leave out the harness's environment block. No run has exercised
  those two sentences.
- None of the test's forbidden strings (30 and 28) is in either request. The phrase wanted in BreezyBot's
  first 6,000 characters moved from 5,346 to 5,506, which leaves 494 characters before that test fails on a
  later edit near the top.
- Tests on the branch: `shiploop-e2e-cloudybot` 8 (the 7 before and the new one), `shiploop-e2e-baseline`
  165, `shiploop-e2e-platform` 176, `shiploop-e2e-environment` 137, `shiploop-guidance` 113,
  `shiploop-domain-words` 5, `shiploop-quality` 9, and the smoke group (12 suites): all pass. The first two
  were run again after the five follow-up edits and pass. `ruff` on the test file: clean.

**Landing.** Two commits on the branch, so that the guide sections stay separable: the two requests with
their test, the README sentence and this record; then the two guides with their change note. The guide commit
carries no `No-E2E-Round` trailer, since no round has exercised the text; two ShipLoop commits already on main
that day carry none either, so a release was already waiting for a round. Fast-forwarded into local main, from
which a `--source checkout` run builds. Not pushed and not released: local main and origin/main have diverged
(26 ahead, 58 behind at 20:23), and both are the owner's call.

**Not run.** A build. No ShipLoop run has built either case from the new requests.

## Main moved again at 20:52: checked, nothing to re-make (2026-12-08, 20:56 to 21:05)

**The owner's words**, about 20:55, after being told that someone else had uncommitted edits to both requests
in the shared checkout: "Try rebasing again and making the edits as you see fit." My reading, not his words:
bring this work onto main as it now stands, and decide the edits myself instead of asking.

**What moved.** `8fcafad3cb7ffe8f4c718a6311b8e05d60a17072` (20:52, built on this work's
`c23c9738d6c94707f5b3b9fa4108d8625d7d0d6f`) added chat-view rules to both requests: tool calls of a turn
grouped in one container that is collapsed by default, and the view following the newest message. 964 and 979
characters, all inside eight existing lines; four more required phrases in the test.

**Check** (read-only, by an Opus agent; `docs/sf-tooling-evidence/main-moved-again-check-20261208.md`). The
branch fast-forwarded to main with no conflict, since it held nothing main lacked. On the new head both
appendices equal the measured text and each other, each of the six sentences of patch v2 that were checked is
present once in each case, the offsets inside the first 6,000 characters are unchanged, and the two tests
that pin the cases pass (8 and 165). The added text says nothing about what is stored or sent again.

**Decision: no edit to either request by this session in this round.**

- Nothing of this work was lost or contradicted, so there is nothing to re-make.
- Each request is one line of JSON, and two others were editing those lines at the time: uncommitted edits to
  `cases.json` in the shared checkout again at 21:02, and the CloudyBot refactor on its own branch. A third
  edit of the same line costs each of them a conflict on the whole line.
- What was noted is wording of the chat view, not of the measured contract: "streamed replies" in BreezyBot
  and "incoming stream scroll" in CloudyBot are the only mention of streaming, with no streaming field in
  either transport sentence. Reported to the owner, not edited.
- One older clash does touch the contract and was sent to the session refactoring CloudyBot: its line 191
  says "(never storing raw private chain-of-thought)" while lines 84 and 99 require the reasoning blocks to
  be kept byte for byte. A build that follows the first cannot send a conversation again unchanged.

**Also superseded:** the correction above says the message to the session refactoring CloudyBot was "queued
and not confirmed read". It was received at about 20:50; that session answered that it builds on this work,
keeps both appendices byte for byte, runs the equality test as proof, and takes up the three points left in
CloudyBot.

## The shape for images, documents and voice is reserved (2026-12-08, from 21:10)

> **Superseded in part at 21:45 the same evening.** BreezyBot's paragraph stood on main from 21:28 to 21:45;
> another author then replaced it, in both requests, with a built image feature. The guide section stands. See
> the next section. What follows is the record as written at 21:25.

**The owner's words.** About 21:10, asking for the best course of action: "keeping in mind that at some point
I want to support multimodal interfaces as well." To the question "Reserve the multimodal data shape in both
requests now?" he answered, about 21:15: "Yes, reserve it". My reading of "multimodal", not his words: images,
documents and voice beside typed text.

**What was there.** Neither request said anything about images, files or voice (a search of both prompts for
twelve such words found none; the two hits for "voice" were inside "invoice"). All 59 runs of this experiment
were text only, and the measured instructions say nothing about files.

**What was read, and from where** (no run):

- Claude ties an image or document in an earlier turn to its exact bytes. A request whose earlier image
  differs fails the same check a changed reasoning block fails. The reference's advice: send a file reference
  or base64 from the first request, size an image before the first request that carries it and never
  afterwards, and return a fetched image inside the result of the tool that fetched it, because old tool
  results can be cleared on the provider's side and an image in a user turn cannot (the Claude API reference
  bundled with the Claude Code app: `shared/model-migration.md`, `shared/preserved-thinking-migration.md`).
- That reference lists image and PDF input and no audio input. Its table of platforms lists the upload-once
  Files API as missing on Amazon Bedrock and Google Vertex (`shared/platform-availability.md`); CloudyBot
  names Bedrock as a provider.
- An Apex callout's request or response is at most 6 MB in synchronous and 12 MB in asynchronous Apex and
  counts toward the heap (Apex Developer Guide, "Execution Governors and Limits", read 2026-12-08 through
  Context7). The same page gave a total heap of 10 MB and 25 MB, not the 6 and 12 I expected, so the guide
  entry states the callout limit and no heap figure.

**Decision: reserve the shape, build nothing.** Seven sentences and one proof, the same in each place:
turns and tool results as ordered lists of typed content blocks; a non-text block stored as a reference to a
file, never inline bytes; the bytes fixed before first use; a record's file only inside a tool's result; a
summary that names the files it folds away; voice kept at the interface; text in a file treated as data, and
sending files outside an administrator's setting. The proof is one storage check: a tool result made of a text
block and a file-reference block reads back and replays unchanged.

- BreezyBot: one paragraph after the stop-reason paragraph, and one required phrase in its test
  (`docs/sf-tooling-evidence/prompt-patch-v3-20261208.md`; applied by a script that finds its place by text,
  because the prompt line moved under this work four times that evening).
- CloudyBot: not edited here. The same seven sentences, with the owner's words, were sent at 21:20 to the
  session rewriting that request, to place in its thread store and REST contract.
- ShipLoop: a section "Images, documents and voice" and one test case in the LLM guide, one entry in the
  Salesforce guide, and a change note. In the same edit the earlier guide sentence that put the per-turn facts
  "at the top of the user's turn" now says after any tool results that message carries, as both requests do.

**Not done, on purpose.** No file tool, no line in the measured instructions, no composer control. A file
tool is a fifth tool beside the four that were measured; before any instruction text is written for it, a
small round is owed (a PDF on a record, a screenshot, an image too large to send).

**The course recommended to the owner at 21:10**, of which only the first step is approved: (1) reserve the
shape; (2) stop editing the requests and run one BreezyBot build from the checkout with `--source checkout`,
which would also be the E2E round a release with the guide sections needs; (3) move each prompt out of its
one-line JSON string into a file of its own, so that Git merges edits by paragraph; (4) release after that
run; (5) the features last, after the small round.

**Applied (21:20 to 21:23).** An Opus worker wrote `test/experiments/sf_tooling/apply_prompt_patch_v3.py`
(it finds its places by text, checks every guard before it writes either file, and does nothing when its text
is already there) and ran it on the branch at main's 21:12 head. The breezybot prompt went from 60,056 to
61,834 characters and from 175 to 177 lines. The inserted paragraph is 1,776 characters and equals the patch
file's text. The phrase that must sit in the first 6,000 characters stayed at 5,506. None of the 30 strings the
test forbids is in the prompt. Both appendices are byte for byte what they were. A second run of the script
changed nothing. Tests on that tree: `shiploop-e2e-cloudybot` 8 OK, `shiploop-e2e-baseline` 165 OK,
`shiploop-guidance` 120 OK, `shiploop-domain-words` 5 OK, `shiploop-quality` 9 OK; ruff clean on the test file.

**Main moved at 21:24, a fifth time.** Commit `ff117ea69065331ed3f3590526336a78cfd00076` (author not
established) takes the signed-in user's name, email, id, profile and role out of the fixed environment block
of both requests and has the model fetch them when needed with `sf_get_environment`. It changed the same
one-line prompt, so the paragraph was not merged by hand: the two files were set back to main's text and the
script was run again on it. The commit that carries the paragraph has the test output from that tree in its
message.

Against the measured runs, that change is outside what was measured. Their environment block held the user's
name, email, id and profile (`test/experiments/sf_tooling/system_prompt.v0.md`). The measured instructions
never refer to that block or to the user's identity (Appendix B searched for it: nothing), and no task in
`tasks.md` asked for the user's own records. So the runs neither support nor contradict it. A question about
"my" records now costs one more tool call; how often the model makes that call unprompted is not known.

**Where main stood.** At 21:12 another session merged the published main into local main. At 21:16 local main
was 8 commits ahead of the published main and none behind, and this work's commits were not among the
published ones. At 21:16 another session also published a release (ShipLoop 2.30.1,
`9392c6b0410dbca8a35865be234ce6f6658e35b5`) that local main did not yet hold at 21:24; it consumed two other
pending change notes, not this work's.

## The reservation was replaced by a built image feature 17 minutes later (2026-12-08, 21:37 to 21:52)

**CloudyBot's part landed at 21:37.** The session rewriting that request placed the same seven points in its
rewrite (`3ab9c18dba1907c34b95e586a6a7bce8353761b2`), as a numbered list after its stop-reason paragraph,
extended to the messages and events of its REST contract, and required by the cloudybot test method. Checked
here at 21:40: Appendix A's four definitions and Appendix B's text equal across the two cases, the breezybot
prompt unchanged since `78a27e2c2c3468d7fc80547dbb69df67768567bd`, no other case changed,
`shiploop-e2e-cloudybot` 8 OK. That rewrite reordered the CloudyBot request (343 lines, 127,070 characters, 9
sections), so the CloudyBot line numbers in this journal and in `docs/sf-tooling-evidence/` are those of the
request before 21:37; `docs/cloudybot-spec-evidence/section_map.json` maps old section numbers to new ones.

**At 21:45 another author replaced the reservation in both requests**
(`469e3a2ba1dcd59e0fe67655695ea6f02f2d3816`; its author field is the owner's, the session is not established).
Its message says image support was built in the live BreezyBot build in the owner's dev org, that live Claude
read the text of an uploaded PNG in one step, and that image support was promoted out of the reservation.
What stands on main:

- BreezyBot: the paragraph of 21:28 is gone. In its place is "Multimodal Image Interchange (Canonical Base64 &
  Multi-Provider Adapters)": user-attached PNG, JPEG, WebP and GIF images, stored as Base64 inside the
  conversation's own records, downscaled in the browser before sending, and sent to each provider in that
  provider's image format. Of the seven reserved shapes one sentence is left: "Keep non-image document/voice
  content under the untrusted-data boundary."
- CloudyBot: the same image feature, with documents and voice still reserved in three points.
- The test requires "Multimodal Image Interchange" and six more phrases per case where it required "Non-Text
  Content Reservation".
- The measured appendices are unchanged in both requests (checked 21:49).

So the statement that BreezyBot reserves the shape and builds no such feature was true on main from 21:28 to
21:45 only. `apply_prompt_patch_v3.py` must not be run again: it would put back a paragraph whose first
sentence forbids a feature the request now asks for. The patch record says so at its top, and its P3-2 line
is no longer in the form the script requires; run against it at 21:51 the script answered "GUARD FAILED ...
Nothing written" and exited 2.

**Where the built feature and the reserved shapes differ** (read from the request text and that commit's
message; this session has not seen the build's code):

1. *Bytes inside the conversation's records, not a reference to a file.* It works: the commit reports
   payloads over 130 KB stored. It also reports three budgets the build had to add because of it (a fixed
   allowance per image in the conversation's size count, a 2.2 MB limit on what is sent again, a 2.4 MB limit
   on reading a conversation for display). On the wire the bytes travel on every call either way, since none
   of the providers is given an upload-once reference.
2. *Older images are replaced by a text description when the conversation is sent again.* The request says
   "keeping full Base64 binary on recent multimodal turns while dehydrating older image turns into concise
   metadata descriptors"; the commit names the newest two image turns. This is the difference to raise.
   Claude's reference lists it as an edit of earlier turns ("Images or documents in earlier turns dropped,
   downsized, or replaced by a placeholder", row `media_stripped` of
   `shared/preserved-thinking-migration/causes.md` in the Claude API reference bundled with the Claude Code
   app) and says each such change "is still an edit that costs the reasoning after it"
   (`shared/preserved-thinking-migration.md`, "Size old messages before they are sent, never after"). With a
   budget of two, every image after the second changes an earlier turn. The request's own rule, a few
   paragraphs earlier, keeps the history "append-only between compactions (never silently dropping single
   turns mid-flight in a way that invalidates cached prefixes or bound `thinking` blocks)". The reference's
   order of preference: downscale so that keeping every image is affordable; if a cap cannot be avoided, strip
   in batches, down to the cap minus a headroom. In this product the step that already rewrites the history
   is compaction.
   **Not observed.** The commit's live check was one image in one step. A conversation with three images on
   Claude would show it: a rejected request or dropped reasoning after the third image, and a cache-read count
   of zero on that call.
3. *User images sit in the user's turn, after any tool results.* As reserved. A record's file through a
   tool's result is not built, and BreezyBot's request no longer says it.

**The guide, same commit as this entry.** The section "Images, documents and voice" stands; nothing in the
build contradicts its sources. Two changes to it:

- The entry "Store a reference, not the bytes" gave a wrong reason: storing a reference does not stop the
  bytes travelling on every call. It now gives the real ones (the conversation can be listed, displayed and
  summarised without loading the bytes) and says the bytes still travel unless the provider has upload-once
  references. The build's three budgets are what the old wording missed.
- A new entry, "Dropping an older image is an edit of the history", from the reference passage quoted in point
  2. The first build of the feature chose the per-image drop the reference warns about, which is the case for
  saying it in the guide. No run shows the entry changes a build.

The pending change note `changes/shiploop/llm-non-text-content-guidance.md` now names the new entry.

**The owner's answer on the next step.** Asked "Run one BreezyBot build from this checkout now?", he answered
at about 21:47: "Not yet". The build, moving the prompts into files of their own, the release and a measured
round on images all stay recommended and not approved. Point 2 is for whoever owns the image text; this session
did not edit the requests after 21:28.

## Not tested

- More than one run per cell, so no variance. Any other model or effort.
- Conversations of more than one user turn, and a conversation long enough to be trimmed.
- A write that a validation rule, a trigger or a permission refuses; a user with narrow permissions.
- Text inside records that tries to instruct the model.
- The Apex routine as a deployed class called from BreezyBot; the tools through BreezyBot's own chat entry
  points; an anonymous Apex call made from inside Apex through the org's own API.
- Round-tripping thinking blocks through Apex JSON handling.
- How the model uses a failed result of the new tools and its hint: none of their 42 query and write calls
  failed.
- Volumes near platform limits (a condition matching thousands of rows).

## State of the org

After each round the sample data equals the export taken before the first run (same counts, same row hashes),
and no `ZZT` row remains in Account, Contact, Opportunity, Case, Lead or Task. The test leads the model deleted
in H2 are in the org's recycle bin. No metadata was changed.

## Decisions

Taken by the session (routine):

- Accepted the headless route's added text as a stated limit and ran; the API route then confirmed the result.
- Ran round 2 on the API route only, because the routes agreed.
- Wrote the spec's defaults from F3, F5, F6 and F7: four tools by default, the host previews every write, and
  anonymous Apex is an option that is off unless the owner turns it on.
- After the review of the spec: the host's preview is built with queries, not with a dry run. A dry run before
  every card runs the org's automation twice and can send things a rollback does not undo. No run compares the
  two.
- For the prompt: the tool definitions and instructions go into the request itself as appendices, not into a
  shipped page, because a page that was only named was not delivered in the earlier study (0 of 3).
- For the prompt: one `error` object for every tool; `external id` as a describe fact; `sf_upsert_record`,
  `sf_get_environment` and the admin tools left as the request had them; no second Apex tool.
- For the guides: the LLM guide gets what holds for any provider and platform, with no Salesforce word in it;
  the Salesforce guide gets the Apex facts. No tool definitions are shipped in ShipLoop.
- Everything on a branch in a worktree of its own, from local main, uncommitted: the main checkout is shared
  with sessions that commit and release from it, and local main is 17 commits ahead of and 51 behind the
  published main. (Changed 2026-12-08 about 20:40 at the owner's word: committed and fast-forwarded into
  local main, so that the next run of either case reads it. Still not pushed, not released.)
- When main had moved: main's text as the base and exact-text operations on it, not my first version in its
  place; both cases get the same four definitions and the same instructions, and a test holds them equal.

The owner's, listed in the spec: whether anonymous Apex is offered at all; what the approval card shows; where
the acceptance run happens.
