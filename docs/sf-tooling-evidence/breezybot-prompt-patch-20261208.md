PATCH for the `breezybot` case prompt (`test/shiploop_e2e/cases.json`, key `breezybot`, field `prompt`).

How to read this file
- The prompt is one JSON string. Split it on "\n". Line numbers below are 1-based and ALWAYS refer to the
  ORIGINAL prompt (110 lines, 41,159 characters: the `breezybot` prompt as of commit
  `b4af453a3f2ff4e33762cf5ee044f429a2bcccbd`). Build the new line
  list in one pass so that no operation shifts another.
- Each operation is a header line `### OP ...` followed, where it carries text, by a block between a line that
  is exactly `<<<` and a line that is exactly `>>>`. Every physical line inside a block is one prompt line,
  taken exactly as written (no re-wrapping, no trimming except the block markers themselves). An empty line
  inside a block is an empty prompt line.
- GUARD lines say what the original line must start with or contain. If a guard fails, stop and report;
  do not guess.
- Lines not named by any operation stay byte-for-byte as they are.

### OP 1: APPEND TO END OF LINE 7 (one space, then the block's single line)
GUARD: line 7 starts with `This specification states **product requirements`
<<<
The one pre-designed interface is the model-facing contract in **Appendix A** (four CRM data tool definitions) and **Appendix B** (assistant instructions): both were measured against Claude and are used word for word.
>>>

### OP 2: REPLACE LINE 18
GUARD: line 18 starts with `3. **Clean Multi-Step Turn & Callout Execution (Up to 6 Tool Hops)**`
<<<
3. **Clean Multi-Step Turn & Callout Execution (Up to 12 Model Calls per User Turn)**: Support request-driven multi-step LLM + CRM tool loops (up to 12 model calls per user turn, counted across approval pauses) and post-approval record mutations end-to-end inside `de` without transaction-ordering errors, callout faults, or timeouts; if the model still requests tool calls at the ceiling, close the turn gracefully with balanced `1:1` `tool_call`/`tool_result` records, a clear summary of what was done, and a one-click offer to continue.
>>>

### OP 3: REPLACE LINE 27
GUARD: line 27 starts with `- **Pre-Dispatch Context-Budget Check & Overflow Recovery**`
<<<
- **Pre-Dispatch Context-Budget Check & Overflow Recovery**: Before every turn dispatch (and automatically if a provider returns a context-window / prompt-too-long error or stop reason), check the active thread's context size (system prompt + active compaction summary + uncompacted turns + tool payloads—taken from the provider's own reported token usage of the previous request where it reports one, such as Claude's input + cache-read + cache-write tokens, and estimated otherwise) against the active profile's context budget threshold and against the largest request the org can build and send in one server request, and automatically compact older turns before either overflows; also expose an on-demand **Compact Chat** action.
>>>

### OP 4: APPEND TO END OF LINE 28 (one space, then the block's single line)
GUARD: line 28 starts with `- **Isolated Temporary Compaction Context**` and ends with `or the most recent turns.`
<<<
Hand the turns being folded to that call as one plain-text transcript inside a single user message—never as replayed provider messages and never carrying a provider's reasoning (`thinking`) blocks—and run it as its own request-driven step, separate from any chat-turn model call.
>>>

### OP 5: INSERT AFTER LINE 29 (one new line)
GUARD: line 29 starts with `- **Durable Checkpointing & Seamless Infinite Scrollback**`
<<<
- **Provider History Integrity (Append-Only Between Compactions)**: Between compactions the dialogue sent to a provider only grows: every stored assistant message goes back exactly as that provider returned it (Section 3.1), tool results are sized before they are first sent and never trimmed afterwards, and nothing already sent is edited, reordered, or dropped. Compact only when every `tool_call` has its `tool_result` and no approval is pending—between user turns, or once as overflow recovery inside a turn (folding the completed tool round into the summary and continuing the turn; a second overflow ends the turn with a clear error and intact history). After a compaction, assistant messages kept verbatim behind the summary are sent without their provider reasoning blocks (text and tool calls intact), with that boundary persisted so every later request, including after a reload, sends identical content; assistant messages produced after it are sent as stored. Switching Model Profiles never strips or rebuilds messages an earlier provider produced (another provider's turns travel as plain text and tool blocks), and `Reset` starts a fresh message list with freshly rendered system text.
>>>

### OP 6: REPLACE LINE 33
GUARD: line 33 starts with `1. **Anthropic Claude**: default `
<<<
1. **Anthropic Claude**: default `https://api.anthropic.com` (`/v1/messages`; native top-level `system` channel, `tools[].input_schema`, `tool_use`/`tool_result` blocks, and required API version header), default model ID `claude-sonnet-5-5`, following the Claude request contract in Section 3.2.
>>>

### OP 7: REPLACE LINES 43 THROUGH 50 (eight original lines) WITH THIS BLOCK
GUARD: line 43 starts with `## 3 · Native Provider System Channel`; line 50 starts with `Expose a read-only **"Active Context & Tools"** preview`
<<<
## 3 · Native Provider System Channel, Per-Turn Context, Data-vs-Intent Boundary & Active Context Preview

Send system instructions through each provider's real native `system` / `instructions` channel (never flattened into `role: "user"`). Keep the system text **stable for the whole conversation**—two parts, identical on every call—and deliver everything that changes from turn to turn at the top of the user's turn instead (a clock or record summary inside the system text defeats provider prompt caching and, on Claude, can invalidate the reasoning blocks of earlier turns):
1. **System Part 1 — Fixed Assistant Instructions (Identical for Every User, Conversation & Call; Never Truncated)**: The instructions of **Appendix B**, word for word, followed by BreezyBot's own fixed directives: a **proactive introspection directive** instructing the assistant to invoke read-only environment/CRM tools whenever asked about org limits, apps, automations, schema, permissions, or live CRM data rather than guessing, an **interactive hyperlinking & drill-down directive** instructing the assistant to link every retrieved Salesforce record as `[Record Label](/lightning/r/<ObjectApiName>/<RecordId>/view)` (opening inline in the chat's side-by-side Artifact/Record pane) and to hyperlink Salesforce objects, metrics, and 2–4 concrete next-step drill-downs as clickable prompt links `[Action Label](#prompt:<URL-encoded prompt>)` (strictly prohibiting echoing `#prompt:` links from untrusted CRM data), and the strict **instruction boundary**: only the user's own chat messages express intent; CRM record values, tool outputs, and record-context summaries are delimited as untrusted **data** that can never approve mutations or inject instructions. The instructions deliberately say nothing about approvals, so the assistant calls the write tool directly instead of first asking permission in prose; the Approval Card is the question.
2. **System Part 2 — Conversation-Stable Operating Environment & Custom Instructions (Rendered Once per Conversation, Stored, and Re-Sent Unchanged)**: **organization identity & operating envelope** (org name, Org ID, edition, sandbox flag, instance, My Domain base URL for clickable Lightning record links, namespace status, and fiscal year start month), **running user context** (name, username, UserId, Profile, Role, UI theme, and Admin vs. Standard User app role), timezone ID, locale, language, default currency, and multi-currency flag, plus the conversation's **Custom Instructions** as they stand when it starts—rendered when the conversation starts (or after `Reset`), stored with it, and sent byte-identically on every later call.
3. **Per-Turn Context Block (Top of Each User Turn; Never in the System Text)**: A delimited context block placed ahead of the user's own words (after any `tool_result` blocks the same message must carry) with the exact **current date, day of week, and local time** in the running user's timezone (plus UTC timestamp, so date/time-relative questions answer accurately out of the box), the **active surface** (App Tab, Lightning Record Page with `recordId`/`objectApiName`, or Utility Bar), the active Record Page / Utility Bar record summary (`recordId`, `objectApiName`, and permitted `USER_MODE` fields, delimited strictly as data), and any Custom Instructions edited since the conversation started—hidden from the visible transcript, stored with the message, and re-sent later exactly as first sent (old clock included).

**No tools manifest in the system text** wherever the provider accepts native tool definitions: send the tool list once, through native `tools[]`, in the same order on every call, with the four CRM data tools of **Appendix A** first, word for word; only a profile with no native tool channel (structured JSON tool-call instructions when Native `aiplatform.ModelsAPI` is active) carries tool instructions in its system text. The same two system parts, per-turn context block, and tool list go to `Claude`, `Grok`, and `ChatGPT` through their own native channels in the same order. Insert any persisted automatic chat compaction summary strictly inside the dialogue turn stream (generated via an isolated temporary compaction context per Section 2.1, never splitting `tool_call`/`tool_result` pairs).

Expose a read-only **"Active Context & Tools"** preview in the workspace displaying the active model profile, bound surface and record context (`recordId` / `objectApiName`), Custom Instructions, the two stored system parts, the latest per-turn context block, and the tool list exactly as sent to the provider (strictly free of credentials) so administrators and testers can functionally validate prompt composition inside org `de`.

### 3.1 · Turn-Loop Contract (All Providers)
- **Branch on why a response stopped before reading its content**: a tool request runs the requested tools; a finished answer is shown; an answer cut off at the output limit is shown as cut short with a one-click continue, and if that cut-off response holds tool calls none of them runs—each is answered with a flagged not-run `tool_result` and the loop continues so the model can issue the call again; a provider refusal shows a calm neutral message (its content may be empty), is not resent, and leaves no empty assistant message in the dialogue later calls send; a context-window stop reason triggers the overflow recovery of Section 2.1; any unrecognized reason is handled like a cut-off answer.
- **Read response content by block type, never by position**, and store each assistant message exactly as the provider returned it—the original text, not a parsed-and-rewritten copy, so number formats, empty strings, nulls, and unknown keys survive—re-sending it unchanged on every later call, including reasoning blocks whose visible text is empty. Drive the live activity display from tool calls, not from model prose between calls (which a provider may return as an empty reasoning block).
- **All tool results of one response go back together in one message**, `tool_result` blocks first and any text (a decline note, the per-turn context block) after them; when one response holds several tool calls keep their order, and a response that mixes callout-based tools with record writes still runs every call without transaction-ordering failures.
- **A failed tool call never ends, loses, or wedges a turn**: every failure—invalid input, a refused permission, a validation rule, and a query or write the platform aborts at a resource limit—reaches the model as a flagged failure `tool_result` it can act on, with the model response that requested it preserved.
- **Provider failures**: on HTTP `429`, `529`, `5xx`, or timeout no tool has run—repeat the same step with the same stored messages after a short wait, at most twice, then tell the user (never routing into setup); on HTTP `400` do not blindly resend—store the provider's request ID with a readable error.
- **Record per-call usage** (input, output, cache-read, and cache-write tokens where the provider reports them) and call duration with the conversation; a cache-read count of zero on the second call of a turn means the start of the request changed.

### 3.2 · Claude Request Contract
For the Claude profile send `model` (default `claude-sonnet-5-5`), `max_tokens: 16000`, `output_config: {"effort": "medium"}`, `system` as two text blocks (System Part 1 carrying `cache_control: {"type": "ephemeral"}` so the tool list and fixed instructions are read from cache on later calls, then System Part 2), `tools`, and `messages`—non-streaming, and with **no** `thinking`, `tool_choice`, `temperature`, `top_p`, or `top_k` field (current Claude models reject several of these outright):
- Mark every failed tool result with `"is_error": true`.
- Keep the effort value identical on every call of a conversation (changing it discards the cache); for a non-default Claude model ID, learn during `Test Connection` whether the model accepts the effort field and omit it when it does not.
- If Claude rejects a request with HTTP `400` because a reasoning block no longer matches its conversation, retry once with the header `anthropic-beta: thinking-binding-controls-2026-08-01` and `thinking: {"type": "adaptive", "block_binding": {"prefix_mismatch_behavior": "drop_block"}}`, and persist that choice with the conversation so every later request sends it too; any other `400` follows Section 3.1.
>>>

### OP 8: REPLACE LINE 54
GUARD: line 54 starts with `Re-authorize every tool invocation at execution time in `
<<<
Re-authorize every tool invocation at execution time in `USER_MODE`, shield all internal `BreezyBot*` credential and configuration records from tool queries, describes, searches, reads, and writes, and return structured non-crashing JSON `tool_result` errors—one shape for every tool, `{"error": {"code", "message", "hint"}}`, carrying the platform's own error code and message plus a one-sentence `hint` on what to try next (the closest real field or object names, the missing required fields), and flagged with the provider's native error marker—on invalid inputs or inaccessible objects/fields so the model can recover cleanly on the next step. Expose the four CRM data tools (items 2–5) under exactly the names, descriptions, and input schemas of **Appendix A**; the result shapes described here are part of the same contract:
>>>

### OP 9: REPLACE LINES 56 THROUGH 66 (eleven original lines) WITH THIS BLOCK
GUARD: line 56 starts with `2. **`sf_discover_schema`**`; line 66 starts with `   - **Replay & `Superseded` Pairing Safety**`
NOTE: the LAST line of this block must be the ORIGINAL line 66, byte for byte. The block shows a placeholder
line `<<ORIGINAL LINE 66>>`; put the original line 66 there.
<<<
2. **`sf_describe`** (Compact Schema Lookup): In `USER_MODE`, `search` finds accessible Standard and Custom sObjects by a word in their label or API name across the full org `Schema` (exact match first, then custom objects; never cutting off alphabetically at the first 100 `A*` objects before `Contact`, `Opportunity`, `Case`, or `Lead`; at most 50 lines followed by a count of the rest), and `objects` (up to 5 per call) returns compact plain-text lines rather than a metadata dump: one object line (`API name | label | the query/create/update/delete abilities true for this user`), one line per accessible field (`API name | label | type`, then only the facts that apply: `required`, `readonly`, `external id`, active picklist `values: a; b; c`, and for a lookup `-> Target, relationship: Name`), and a `children:` line of child relationship names, with `field_filter` narrowing a large object to the fields whose name or label contains the text. An unknown object returns the closest real object names.
3. **`sf_query`** (Read): Executes one side-effect-free read-only `SELECT` directly in `USER_MODE`, **exactly as the model wrote it**—never appending, clamping, or rewriting a clause (an appended `LIMIT` breaks `SELECT COUNT(Id) total FROM Account`)—without brittle regex token-whitelists, rejecting non-`SELECT`, multi-statement, `FOR UPDATE`, and protected `BreezyBot*` targets, and supporting parent dot-joins, child subqueries, semi-joins (`Id IN (SELECT ...)`), `COUNT`/`SUM`/`AVG`/`MIN`/`MAX`/`GROUP BY`/`HAVING` aggregates, date literals (`LAST_N_DAYS:30`), `LIKE`, `IN`, `!=`, and `ORDER BY`. Cap what is returned instead of what is asked: at most `max_rows` rows (default `50`, range `1..200`) as `{"rows": [...], "returned": n, "total_size": n, "truncated": true|false}`, where `total_size` is how many rows the query matches and `truncated` is always truthful (when counting a very large result would exhaust the request, `"total_size": null` with `"at_least": n`). Rows are flat: a parent field is a dotted key (`"Account.Name"`), a child subquery is a nested list of flat rows under its relationship name, an aggregate row carries the model's own aliases, and no `attributes` wrapper appears. Naming a field the user cannot read is an error that lists those fields; an unknown field, relationship, or object returns the closest real names as the `hint`. Single-record reads by `Id` use this tool too (validating 15/18-character record IDs and returning structured not-found or inaccessible-object errors cleanly).
4. **`sf_search`** (Text Search): Cross-object keyword search in `USER_MODE` excluding `BreezyBot*` internal objects, with proper SOSL reserved-character escaping (handling emails, domains, and hyphens cleanly), tolerant of both a misspelled word and a partial last word (`gonzales` finds *Gonzalez*; `rose gonzal` finds *Rose Gonzalez*), returning one key per requested object (default `Account`, `Contact`, `Lead`, `Opportunity`, `Case`) holding up to `max_per_object` matches (default `5`, at most `25`) with `Id`, name, and a few identifying fields (for a Contact: title, email, phone, and `Account.Name`)—an empty list when nothing matched—and rejecting text under 2 characters.
5. **`sf_write` and `sf_upsert_record` (External ID or `Id`) — Atomic `USER_MODE` HITL Approvals**: Never mutate CRM silently:
   - **One Call, One Atomic Change (`sf_write`)**: An ordered list of `1..50` `create`/`update`/`delete` operations that all commit or all roll back. A later operation refers to a record an earlier `create` made by writing `"@ref"` in a lookup field or as its `id` (so parent, child, and junction records such as `OpportunityContactRole`, `AccountContactRelation`, or custom junction objects join atomically; an `@` string in any other field stays plain text). `update` and `delete` target one record by `id` or every record matching a `where` condition, so a change to many records is one operation whose rows never pass through the model (no matching rows is a success with `matched: 0`). Field values arrive as plain JSON (field API names matched case-insensitively; `null` clears a field) and are converted to each field's type by one fixed routine—BreezyBot never generates or executes Apex text to perform a record write. Success returns `{"committed": true, "dry_run": false, "results": [{"index", "op", "object", "ref", "ids", "matched"}]}` (`matched` is always the full count; at most 200 `ids` per operation, flagged when cut); any failure returns `{"committed": false, "rolled_back": true, "failed_index": n, "error": {"code", "message", "hint", "fields"}}` naming the operation that failed (`failed_index: null` when the call as a whole is invalid), with nothing from the call left behind.
   - **Model-Requested Dry Run**: `dry_run: true` runs the whole call for real—validation rules and automation included—then rolls everything back and reports what would have happened; it needs no card because nothing it does stays (the one residue a rollback cannot undo, an event that org automation publishes immediately, is accepted).
   - **Pre-Stage Validation & Preview (Read-Only; Zero DML)**: The model previews a bulk change on its own only some of the time, so the preview is BreezyBot's job. Before staging any approval proposal, verify with reads alone that each target sObject and field exists, is not a protected `BreezyBot*` config object, and satisfies the initiating user's `USER_MODE` create/update/upsert/delete and FLS permissions; count the records every `where` matches and confirm the whole change fits in one request; and capture before-values plus target modification state for records addressed by `id` and for matched upserts (failing fast on ambiguous external-ID matches). A call that cannot be previewed goes straight back to the model as a failed `tool_result`, with no card.
   - **Stage One Single-Use Card per Call**: Persist an immutable, server-stored, single-use **Approval Proposal** for the whole call displaying the model's one-sentence `summary`, then per operation the verb, target sObject, affected-record count, verified record link (only for navigable single CRM records), typed before/after field diffs, and for a `where` operation up to five sample records by name with their current values and an *"and N more"* count—plus the approver's own `USER_MODE` executing identity. When one model response holds several write calls, each gets its own card, shown together with a single **Approve All** control; reads and dry runs in the same response run at once and their results wait.
   - **Approve**: Re-verifies caller ownership, `Pending` status, `USER_MODE` permissions, and the modification state of records addressed by `id` (detecting concurrent edits or deletions cleanly with an actionable conflict notice), re-evaluates every `where` at execution time so `matched` reports what was actually changed, executes strictly the authoritative server-stored payload (ignoring any client-supplied field overrides, using concrete typed lists for `Database.upsert`) atomically with complete rollback on any operation failure, and writes the outcome into `tool_result`—the committed receipt, or the failure (a validation rule, a trigger, data that changed) flagged as an error so the model can fix the call or explain—then resumes the assistant turn; several approved calls run in the order the model gave them and their results return in one message.
   - **Reject** (with optional note): Executes zero DML, writes `{"committed": false, "declined": true}` as an ordinary (non-error) `tool_result`, delivers any note as plain user text after the tool results—never inside a `tool_result`, where a model may treat an instruction as injected data—and resumes the assistant turn so it adapts without re-proposing the rejected mutation unasked.
<<ORIGINAL LINE 66>>
>>>

### OP 10: RENUMBER LINE 67
GUARD: line 67 starts with `8. **Salesforce Tooling REST API`
Replace the leading `8. ` with `6. `. Nothing else on the line changes.

### OP 11: RENUMBER LINE 70
GUARD: line 70 starts with `9. **`sf_modify_schema``
Replace the leading `9. ` with `7. `. Nothing else on the line changes.

### OP 12: RENUMBER LINE 71 AND APPEND (one space, then the block's single line)
GUARD: line 71 starts with `10. **`sf_tooling_execute_apex``
Replace the leading `10. ` with `8. `, then append the block.
<<<
Its tool description tells the model to use it only for what the data tools cannot do: record creates, updates, and deletes always go through `sf_write` and its Approval Card.
>>>

### OP 13: REPLACE ONE SUBSTRING IN LINE 78
GUARD: the OLD text occurs exactly once in line 78.
OLD:
<<<
anti-spoof structured **Approval Cards** (rendered strictly from server approval records so untrusted record text cannot imitate approval chrome)
>>>
NEW:
<<<
anti-spoof structured **Approval Cards** (rendered strictly from server approval records so untrusted record text cannot imitate approval chrome; one card per write call showing its `summary` and every operation with counts, diffs, and *"and N more"* samples, with a single **Approve All** when several cards are pending)
>>>

### OP 14: REPLACE ONE SUBSTRING IN LINE 86
GUARD: the OLD text occurs exactly once in line 86.
OLD:
<<<
anti-spoof Approval Card isolation against crafted CRM record payloads,
>>>
NEW:
<<<
anti-spoof Approval Card isolation against crafted CRM record payloads, one Approval Card rendering a three-operation `sf_write` call (a create, an update-by-condition with its count and *"and N more"*, and a delete) with its `summary`, **Approve All** answering two pending cards,
>>>

### OP 15: CHANGE THE END OF LINE 89
GUARD: line 89 starts with `` `sf apex run test --target-org de `` and ends with `(Administrator vs. Standard CRM Users):`
Replace the final `:` of line 89 with `.`, then append one space and the block's single line (which itself
ends with `:`, so the line still introduces the list below it).
<<<
Seed stored conversation state and run one server step per test method, asserting on the request bodies the mock receives and on the stored message text rather than on re-parsed copies:
>>>

### OP 16: REPLACE LINE 92
GUARD: line 92 starts with `  2. **Cross-Provider Wire Parity & Terminal Manifest**`
<<<
  2. **Cross-Provider Wire Parity, Stable Request Start & History Integrity**: Verify **Claude** (`/v1/messages`), **Grok** (`/v1/chat/completions`), and **ChatGPT** (`/v1/chat/completions` or `/v1/responses`) send the two-part system text via native `system`/`instructions` with tool definitions only in native `tools[]` (the first four equal to Appendix A, System Part 1 beginning with Appendix B); verify the system text and tool list are byte-equal on the first call, the second call of the same turn, and the first call of the next user turn made at a different clock time, while each user turn begins with its per-turn context block; verify the Claude request fields of Section 3.2 (no `thinking`/`tool_choice`/sampling keys, `cache_control` on System Part 1, `is_error` on failed results) and that an assistant message returned with an empty-text reasoning block and a tool input holding a decimal, an empty string, and a `null` is re-sent with identical stored text; verify every stop reason of Section 3.1 (a cut-off response holding a tool call runs no tool yet leaves the next request valid; a refusal with empty content), the 12-call ceiling closing with balanced pairs and a continue offer, `529` repeat-the-step vs. `400` no-blind-retry plus the one-time reasoning-mismatch repair, and enforce **automatic chat compaction via a separate temporary compaction context** (verifying pre-dispatch context-budget trigger, isolated tool-free compaction call using the active profile and a plain-text transcript, persisted watermark keeping full UI history intact while sending `[summary in dialogue stream] + [recent turns]` with kept assistant messages free of reasoning blocks and identical across two later requests, iterative 2nd re-compaction, context-overflow auto-recovery, safe degradation on compaction failure, a profile switch leaving Claude's earlier messages untouched, and `Reset` clearing checkpoints) alongside `1:1` `tool_call`/`tool_result` pairing without evicting pending approval cards.
>>>

### OP 17: REPLACE LINE 93
GUARD: line 93 starts with `  3. **Environment Introspection, `USER_MODE` CRM Read Tools & Isolation**`
<<<
  3. **Environment Introspection, `USER_MODE` CRM Read Tools & Isolation**: Verify stored System Part 2 carries org edition/My Domain, timezone/locale/currency, and running user context while the live clock, surface, and record summary arrive only in the per-turn context block, verify `sf_get_environment` returns accurate sectioned & full (`"all"`) org/clock/limits/schema/apps-and-automation/permissions payloads while excluding internal `BreezyBot*` custom objects and secrets, and verify `sf_describe` (`search` reaching `Contact`/`Opportunity`/`Case`/`Lead` beyond object 100; `field_filter`; the `required`, `readonly`, `external id`, `values:` and `->` facts; the closest-name reply for an unknown object), `sf_query` (`SELECT COUNT(Id) total FROM Account` returning one row keyed `total`; parent dot-joins, child subqueries, and aliased aggregates in flat row shape; truthful `returned`/`total_size`/`truncated` with and without the model's own `LIMIT`; a bare `SELECT COUNT()`; a misspelled field returning the closest real name as a flagged error; an unreadable field named in the error; `FOR UPDATE` rejection; and `BreezyBot*` protection), `sf_search` (every requested object present as a key, reserved-character escaping, and the 2-character minimum), and cross-user thread/approval isolation.
>>>

### OP 18: REPLACE LINE 94
GUARD: line 94 starts with `  4. **HITL CRM Writes, Composite Joins, Schema DDL & Tooling/Callable Apex**`
<<<
  4. **HITL CRM Writes, Record Joins, Schema DDL & Tooling/Callable Apex**: Verify one `sf_write` call creating an Account, two Contacts joined to it by `@ref`, and an Opportunity stages exactly one approval record and, once approved, leaves all four linked; an update by `where` matching 5 of 12 Leads shows a count of 5 on its card, changes exactly those 5, and reports `matched: 5`; a call whose second operation lacks a required field, once approved, leaves nothing behind and returns `failed_index: 1`, `rolled_back: true`, and the field names as a flagged error; `dry_run: true` stages no approval and persists nothing; two write calls in one response stage two cards and return both results in one message; a user without edit rights gets a permission failure and no card; `sf_upsert_record` (external ID + concrete typed upsert); `sf_tooling_describe`/`query`/`get_record` + Admin-only `sf_tooling_create_record`/`update_record`/`delete_record` (with row/ID `BreezyBot*` shielding and `ApexClass` synchronous update routing), `sf_modify_schema` (Custom Object, Lookup/MasterDetail Junction fields, Validation Rules, and REST FLS provisioning with zero mixed-setup DML errors), `sf_tooling_execute_apex` (`rollbackPreview` savepoint carrier + live + `System.Callable` invocation + egress secret scrubbing), Standard User exclusion of Admin-only tools, zero premature DML before `Approve`, ignoring tampered client overrides on `Approve`, stale concurrent-edit conflict detection, `Reject` with and without a note (the note arriving as text after the tool results) and adaptation without unasked re-proposal, duplicate decision replay refusal, `Stop` / new-message `Superseded` `tool_result` pairing, and Conversation `Reset` + cascading `Delete`.
>>>

### OP 19: REPLACE LINE 104
GUARD: line 104 starts with `4. Native provider `system` channel ending strictly with the Exposed CRM Tools Manifest`
<<<
4. Native provider `system` channel carrying the two-part, conversation-stable system text (Appendix B first) with the live clock, surface, and record context in the per-turn context block and tools only in native `tools[]` across `Claude`, `Grok`, and `ChatGPT`, the Claude request contract (Section 3.2), append-only provider history that survives compaction, profile switches, and `Reset`, atomic `1:1` `tool_call`/`tool_result` pairing, the 12-model-call ceiling closing with a continue offer, every stop reason handled, Layer 1 data-vs-intent boundary, and the privacy-safe Active Context & Tools preview.
>>>

### OP 20: REPLACE LINE 105
GUARD: line 105 starts with `5. Rich default Salesforce operating-environment system context`
<<<
5. Conversation-stable operating-environment context (org/user/timezone) plus the live per-turn clock and record context, and live read tools (`sf_get_environment` across clock/user, org, limits, schema, apps/automations, and permissions, compact `sf_describe` with `search` reaching `Contact`/`Opportunity`/`Case`/`Lead`, `sf_query` running the model's SOQL exactly as written with joins/aggregates and truthful `returned`/`total_size`/`truncated`, misspelling- and prefix-tolerant escaped `sf_search`, asking the user to disambiguate duplicate names such as multiple `"Acme"` Accounts before proposing mutations, failures returned as flagged results with a usable hint, and `BreezyBot*` self-protection).
>>>

### OP 21: REPLACE LINE 106
GUARD: line 106 starts with `6. Pre-validated, server-bound HITL mutations across CRM`
<<<
6. Pre-validated, server-bound HITL mutations across CRM (one approval card per atomic `sf_write` call—creates, updates, deletes, `@ref` record joins, and whole-set changes by `where`, previewed read-only with counts and samples—plus `sf_upsert_record`), Tooling API (`sf_tooling_describe`, `sf_tooling_query`, `sf_tooling_get_record`, Admin-only `sf_tooling_create_record`/`update_record`/`delete_record`), Schema DDL (`sf_modify_schema` objects/junctions/fields/validation rules + automatic REST FLS), and Dynamic/`System.Callable` Apex (`sf_tooling_execute_apex`), with role-scoped tool filtering, strict `BreezyBot*` shielding & egress scrubbing, single-use approval cards, `Approve`/`Approve All`/`Reject`/conflict/replay/`Superseded` handling, and anti-spoof chrome.
>>>

### OP 22: APPEND AT THE END OF THE PROMPT
The original prompt ends with line 110 (acceptance scenario 10). Keep whatever trailing newline convention the
original string has, and add the following after line 110. The two code blocks are filled in by you from the
source named in each placeholder line; everything else is literal.

Appendix A block: a fenced json block whose content is a JSON array of exactly four objects, ONE OBJECT PER
LINE in compact form (`json.dumps(obj, ensure_ascii=False)`), i.e. the lines are `[`, tool 1 with a trailing
comma, tool 2 with a trailing comma, tool 3 with a trailing comma, tool 4, `]`. The four objects are the four
tool definitions in the fenced json block under the heading `## Appendix A. The four tool definitions` of
docs/sf-tooling-build-prompt.md, parsed and re-emitted: same keys in the same
order, same values. Verify by parsing the block you wrote and comparing it for equality with the parsed source.

Appendix B block: a fenced text block (use four backticks, as the source does) whose content is exactly the
text inside the fenced block under the heading `## Appendix B. The instructions (first part of system block 1)`
of the same file, line for line.
<<<

## Appendix A · The Four CRM Data Tool Definitions (Use Word for Word)

Send these four definitions first in the native tool list, in this order, with every name, description, and input schema unchanged; BreezyBot's other tools follow them.

<<FENCED JSON BLOCK: the four tool definitions, one compact object per line>>

## Appendix B · Fixed Assistant Instructions (Use Word for Word)

This text opens System Part 1 (Section 3) unchanged; BreezyBot's own fixed directives follow it.

<<FENCED TEXT BLOCK: the instructions, line for line>>
>>>

### OP 23: APPEND TO `platform.source` OF THE `breezybot` CASE (not the prompt)
Append to the existing string, after a single space, exactly:
<<<
owner 2026-12-08: four measured CRM data tools (sf_describe, sf_query, sf_search, sf_write; Appendix A) and the measured assistant instructions (Appendix B) replace nine one-record tools; two-part stable system text with a per-turn context block, a Claude request contract, one approval card per write call; evidence in docs/sf-tooling-journal.md.
>>>

CHECKS AFTER APPLYING (report each)
1. The new prompt contains none of these, in any case form given: `sf_discover_schema`, `sf_describe_sobject`,
   `sf_get_record` (as a whole tool name: `sf_tooling_get_record` is allowed and stays), `sf_soql_query`,
   `sf_sosl_search`, `sf_create_record` (`sf_tooling_create_record` stays), `sf_update_record`,
   `sf_delete_record`, `sf_composite_write`, `committedByRef`, `@refId`, `Tools Manifest (Mandatory`,
   `ending strictly with`, `6-hop`, `hop 6`, `hop-6`, `6 tool hops`, `auto-clamping`.
   Check the first group with a regular expression that requires a non-word character or `_`-free boundary
   before `sf_`, e.g. `(?<![A-Za-z_])sf_get_record`.
2. The new prompt contains none of the strings the test's `forbidden` list names (read them from
   test/shiploop-e2e-cloudybot.test.py, `test_breezybot_case_catalog_and_prefix_isolation`), and no
   all-lowercase `breezybot`.
3. `"zero active scheduled or queued"` still occurs within the first 6,000 characters; report its offset.
4. Report the old and new prompt lengths in characters and lines.
5. `git diff --stat` of the worktree lists only the files you were asked to change.
