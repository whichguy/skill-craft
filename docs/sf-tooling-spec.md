# Salesforce tools for Claude: build spec

Version 1, 2026-12-08, corrected after one builder-style review (journal, "Review of the spec"). The experiments behind it: [sf-tooling-journal.md](sf-tooling-journal.md). The prototype:
`test/experiments/sf_tooling/`.

**What this is for.** It is the input for a build prompt: the text handed to a builder (a person or a coding
agent) who adds these tools to a chat assistant that lives inside a Salesforce org, such as BreezyBot. It gives
the tool definitions and the system prompt to use as written, the contract each tool must meet, the Claude API
request, how writes are approved, and the checks that say the build works.

**Labels.** Every requirement carries one:

- `[measured]`: shown in the runs in the journal. Claude Sonnet 5.5, medium effort, one run per case: 59 runs
  in all, 30 with the new tools (29 of those with the optional Apex tool also offered, one with the four tools
  alone) and 29 with BreezyBot's nine tools.
- `[reference]`: from the Claude API reference for Sonnet 5.5 or from Salesforce's platform limits. Not
  exercised in the runs.
- `[proposed]`: a design choice of this spec that has not been run.

## 1. The design in brief

1. Claude gets four tools: `sf_describe` (the data model), `sf_query` (one SOQL query), `sf_search` (text
   search) and `sf_write` (create, update and delete in one transaction). A fifth, `sf_apex` (anonymous Apex),
   is an option that stays off unless the owner turns it on (section 8).
2. Every tool runs in Apex as the signed-in user. Writes need no generated or ephemeral Apex: one fixed routine
   executes a JSON list of operations (section 7). `[measured]` for the routine as an Apex block.
3. One `sf_write` call can hold many operations, refer to records it created a moment earlier, and change every
   record that matches a condition. Against BreezyBot's current one-record tools this cut write calls, which
   are approval cards, from 20 to 5 over thirteen everyday tasks and from 70 to 1 on a 70-record update. It
   cost a quarter as much over the everyday tasks on the API route (half as much through headless Claude Code)
   and a tenth as much on the bulk update. Both designs got every task right. `[measured]`
4. The host previews every write (which records, how many, what changes) and shows one approval card per
   `sf_write` call. The model is not relied on to preview: it did a dry run before one of four writes by
   condition. `[measured]` for the finding, `[proposed]` for the card.
5. The request uses `claude-sonnet-5-5` at `medium` effort with the instructions cached `[measured]`. Within a
   conversation the `system` blocks, the `tools` list and all earlier messages are sent unchanged on every
   call `[reference]`.

## 2. Where things run

```
 browser (LWC chat)
      |  one Apex call per step
      v
 Apex controller ---- HTTPS callout ----> Claude Messages API
      |                                     (tools[] = the definitions in appendix A)
      v
 tool executor, Apex, as the signed-in user
      sf_describe -> Schema describe
      sf_query    -> Database.query(soql, AccessLevel.USER_MODE)
      sf_search   -> Search.query(sosl, AccessLevel.USER_MODE)
      sf_write    -> the write routine: savepoint, DML in USER_MODE, rollback
```

- **The tools travel in the request.** They are client tools of the Messages API: the definitions go in
  `tools[]`, the model answers with `tool_use` blocks, Apex runs them and answers with `tool_result` blocks.
  No MCP server is needed inside Salesforce. The same definitions also work as MCP tools for a client outside
  the org: the prototype served them both ways and the two gave the same results. `[measured]`
- **One model call per Apex transaction, callout first.** Apex refuses a callout after uncommitted DML in the
  same transaction. So a step is: call Claude, then run the tools it asked for, then return to the browser,
  which starts the next step. `[reference]`. BreezyBot already works this way (read from its code).
- **As the user.** Queries, searches and DML all pass `AccessLevel.USER_MODE`, which applies the user's object
  permissions, field permissions and sharing. `[measured]` for `sf_write` with an administrator;
  `[reference]` for a user with narrower rights, which was not tested.
- **What the prototype did not do.** Its three read tools called the org's REST API from outside. Only
  `sf_write` ran as Apex. The contracts in section 3 are what the model was given; building the read tools in
  Apex is `[proposed]` and noted where it differs.

## 3. The tools

Definitions to send, word for word, are in appendix A. This section is the contract behind them: what each
call does, what comes back, and how a failure looks. A tool result is a string. On failure the `tool_result`
block also carries `"is_error": true`; on success the key is absent.

The shapes are `[measured]` by direct checks of the tools. How the model uses a failure is not: none of its 42
query and write calls in the 30 runs of the new design failed. In the baseline runs it recovered from each of
the three failed calls on its next call.

General failure shape, used by every tool except where a section says otherwise:

```json
{"error": {"code": "INVALID_FIELD", "message": "No such column 'Nmae' on entity 'Account'. (row 1, column 8)", "hint": "Closest fields on Account: Name"}}
```

`code` is Salesforce's error code or one of the tool's own. `message` is Salesforce's message with its
position header turned into the suffix shown. `hint` is `null` or one sentence that tells the model what to try
next, so that it can fix the call on its next attempt.

### 3.1 `sf_describe`

Returns plain text, not JSON. `[measured]`

```
Account | Account | queryable/createable/updateable/deletable
SLA__c | SLA | picklist | values: Gold; Silver; Platinum; Bronze
SLAExpirationDate__c | SLA Expiration Date | date
AccountId | Account ID | reference | -> Account, relationship: Account
LastName | Last Name | string | required
Name | Full Name | string | readonly
children: Contacts (Contact.AccountId), Opportunities (Opportunity.AccountId), ...
```

- Object line: API name, label, then the abilities that are true, or `not queryable`.
- Field line: API name, label, type, then only the facts that apply, in this order: `required` (must be set on
  create: createable, not nillable, no default), `readonly`, `values: a; b; c` (active picklist values, the
  stored value), and for a lookup `-> Target, relationship: Name`.
- Left out on purpose: length, precision, defaults, help text, record types, inactive values, and the fields
  `IsDeleted`, `SystemModstamp`, `LastViewedDate`, `LastReferencedDate`.
- `field_filter` keeps the fields whose API name or label contains the text, ignoring case.
- `search` mode: a line `objects matching "<word>": <n>`, then one object line each, exact match first, then
  custom objects, then shorter names; at most 50, then `(N more not shown; use a more specific word)`.
- At most 5 objects per call; a sixth is skipped with a sentence saying so.
- Unknown object: the line `Unknown object "Acount". Closest object names: Account, AccountFeed, ...`. The
  result is marked as an error only when no requested object could be described.
- Neither `search` nor `objects`: the general failure shape with code `BAD_INPUT`.

Changes for the build, all `[proposed]`:

- The `children:` line listed every child relationship on every call, including feeds, histories and shares,
  and ignored `field_filter`. It was most of the 4,341 characters the SLA lookup returned. When `field_filter`
  is given, apply it to the children line too (match on relationship name or child object) and print
  `children: (none match)` when empty. Without a filter, leave out children whose object name ends in `Feed`,
  `History`, `Share` or `ChangeEvent`.
- De-duplicate picklist values.
- In Apex: `Schema.describeSObjects` for `objects`; for `search`, the global describe or a query on
  `EntityDefinition`. The text format is the contract, not the API used.

Why it matters: on the one custom-field question, this tool returned 4,341 characters where BreezyBot's
describe returned 30,575, and that was most of a four- to five-fold cost difference on the task. `[measured]`

### 3.2 `sf_query`

Runs the model's SOQL as written and returns flat rows. `[measured]`

```json
{"rows": [{"Name": "Arthur Song", "Account.Name": "United Oil & Gas Corp.", "Account.Owner.Name": "OrgFarm EPIC"}],
 "returned": 3, "total_size": 7, "truncated": true}
```

- **Never change the model's SOQL.** No `LIMIT` is added. BreezyBot's current tool appends `LIMIT 200`, which
  makes Salesforce reject a `COUNT(field)` query that has no `GROUP BY`, such as
  `SELECT COUNT(Id) total FROM Account`; that was the cause of all three failed calls in the baseline runs.
  `[measured]`
- `max_rows` defaults to 50 and is held between 1 and 200. `rows` holds at most that many.
- `truncated` is true when the query matches more rows than were returned. `total_size` is how many it
  matches (after the model's own `LIMIT`, if it wrote one).
- Row shape: a parent field becomes a dotted key (`"Account.Name"`); the `attributes` entry is dropped; a
  child subquery becomes a list of flat rows under the relationship name
  (`"Contacts": [{"LastName": "Gonzalez"}]`); an aggregate row carries the aliases the model gave
  (`{"StageName": "Closed Won", "n": 18, "total": 3645000.0}`).
- Only one `SELECT` statement, no semicolon: otherwise code `NOT_A_SELECT`.
- Hints on failure: for an unknown field, `Closest fields on <Object>: ...` (five at most); for an unknown
  relationship, the object's relationship names, closest first; for an unknown object, the closest object
  names; plus reminders for an unquoted date, `SELECT *`, and a missing `GROUP BY`.

Changes for the build, all `[proposed]`:

- The prototype got `total_size` free from the REST API. In Apex, read the result with a SOQL for-loop: keep
  the first `max_rows` rows and count the rest. If counting would pass the transaction's query-row limit, send
  `"total_size": null` and `"at_least": <rows counted>`. `truncated` must always be right. Read an aggregate
  query as a plain list instead; its rows are groups and are few. The query-row limit belongs to the
  transaction, so every tool call of one step shares it.
- A bare `SELECT COUNT() FROM ...` returns no rows from the REST API, and the prototype reported it as
  `returned: 0, truncated: true`. In Apex run it with `Database.countQuery` and return
  `{"rows": [{"count": N}], "returned": 1, "total_size": 1, "truncated": false}`.
- In user mode, naming a field the user cannot read is an error, not a missing column. Return the general
  failure shape with the unreadable field names in `hint`, and change one sentence of the description to
  match (appendix A, edit 1).
- Cap a relationship hint at the ten closest names. The prototype listed all of them, about 1,600 characters.

Why raw SOQL: none of the 27 queries Sonnet wrote for this tool in the 30 runs of the new design was rejected.
They include parent fields by dot, child subqueries, a "has none" filter with `NOT IN`, and grouped counts and
sums. A structured query builder would add surface and remove nothing. `[measured]`

### 3.3 `sf_search`

Runs two SOSL searches and merges them. `[measured]`

```
FIND {rose gonzales} IN ALL FIELDS RETURNING Account(Id, Name, Industry, BillingCity, BillingState LIMIT 5), Contact(...), ...
FIND {rose gonzales*} IN ALL FIELDS RETURNING <the same list>
```

The first form keeps Salesforce's spelling correction ("Gonzales" finds "Gonzalez"); the second matches a
partial last word but switches correction off. Results of the first come first; duplicates are dropped by
`Id`; each object keeps at most `max_per_object` (default 5, at most 25). SOSL's reserved characters in the
text are escaped with a backslash.

```json
{"Contact": [{"Id": "003...", "Name": "Rose Gonzalez", "Title": "SVP, Procurement", "Email": "rose@edge.com", "Phone": "(512) 757-6000", "Account.Name": "Edge Communications"}],
 "Account": [], "Lead": [], "Opportunity": [], "Case": []}
```

Every requested object is a key, with an empty list when nothing matched. Fields returned:

| Object | Fields |
|---|---|
| Account | Id, Name, Industry, BillingCity, BillingState |
| Contact | Id, Name, Title, Email, Phone, Account.Name |
| Lead | Id, Name, Company, Status, Email |
| Opportunity | Id, Name, StageName, Amount, CloseDate, Account.Name |
| Case | Id, CaseNumber, Subject, Status, Priority, Account.Name |
| any other | Id and the object's name field |

Failures: `TOO_SHORT` under 2 characters; `INVALID_TYPE` with the closest object names for an unknown object.

### 3.4 `sf_write`

Runs a list of operations in order inside one transaction. `[measured]`

Success (Ids shortened here), and a dry run (same shape, `committed` false and `dry_run` true):

```json
{"committed": true, "dry_run": false, "results": [
  {"index": 0, "op": "create", "object": "Account", "ref": "acct", "ids": ["001..."], "matched": 1},
  {"index": 1, "op": "update", "object": "Lead", "ref": null, "ids": ["00Q...", "00Q..."], "matched": 70}]}
```

Failure. Everything in the call is rolled back and nothing after the failed operation runs:

```json
{"committed": false, "rolled_back": true, "failed_index": 1,
 "error": {"status_code": "REQUIRED_FIELD_MISSING", "message": "Required fields are missing: [StageName, CloseDate]", "fields": ["StageName", "CloseDate"]}}
```

Rules:

- `create` takes `fields` and an optional `ref`. `update` and `delete` take exactly one of `id` or `where`;
  `update` also takes `fields`. Anything else fails with `INVALID_OPERATION` and a sentence naming the rule.
- A string value `"@name"` in a lookup field, or as an `id`, is replaced by the Id of the earlier `create`
  with that `ref`. An unknown name fails with `UNKNOWN_REF`. In any other field a string that starts with `@`
  stays text. (The prototype also replaced a known name in a non-lookup field; the build should not.
  `[proposed]`)
- `where` is a SOQL condition on the operation's object. The routine selects the matching Ids as the user and
  changes all of them in **one** DML statement. No rows matched is a success with `matched: 0`.
- Field names are matched ignoring case. Values are converted by Salesforce itself (section 7). `null` clears
  a field.
- At most 50 operations per call. Sixty computed updates took two calls in one response of about 6,200
  output tokens, so 50 keeps one response well inside the limits of section 5.
- A dry run executes everything, so validation rules, triggers and flows really run, then rolls back. Ids of
  records "created" in a dry run do not exist afterwards. The rollback undoes the database changes. What the
  org's automation sends out of the transaction is a risk to check in each org: a platform event published
  immediately is not undone, and email or queued jobs started by automation were not tested. `[reference]`
- `summary` is required. The description promises the model that it is shown to the user and kept; the build
  must do both (section 6).
- A failure inside the routine uses the failure shape above. `status_code` is Salesforce's DML status code or
  one of the routine's own: `INVALID_TYPE` (unknown object), `INVALID_FIELD` (no such field), `INVALID_ID`,
  `INVALID_OPERATION`, `UNKNOWN_REF`.
- Directly checked in the prototype: a create with a `ref`, a dry run and a real run by `where`, and the
  rollback of a whole call on a missing required field. The routine's own codes are in its code but were not
  exercised.

Changes for the build, all `[proposed]`:

- Group neighbouring operations of the same kind on the same object into one DML statement, so that triggers
  see lists and fifty updates are not fifty statements. The prototype ran one query and one statement per
  operation. Keep order where a `ref` makes one operation depend on another.
- On a DML failure report the failed operation's `index`, and for a `where` operation the Id of the first
  record that failed and how many failed. The prototype reported the first error only, without the record.
- A governor-limit error cannot be caught in Apex. For a `where` operation count first, with
  `Database.countQuery('SELECT COUNT() FROM <object> WHERE <condition>', AccessLevel.USER_MODE)`, before
  selecting any Id, and fail cleanly with `TOO_MANY_ROWS` and the count when the rows would not fit in what
  the transaction has left (`Limits.getLimitDmlRows() - Limits.getDmlRows()`).
- Two failures the prototype reported differently should use the same failure shape: a call refused before
  anything runs (`BAD_INPUT`: no operations, or more than 50), with `"failed_index": null`; and a `where`
  that Salesforce cannot parse, as `MALFORMED_QUERY` with Salesforce's message and the operation's index. The
  prototype sent the first in the general shape and put the exception's type name in `status_code` for the
  second.
- Return at most 200 Ids per operation, with `"ids_truncated": true` when there were more; `matched` is always
  the full count.
- `INVALID_FIELD` should carry the closest field names as its hint, as `sf_query` does.
- For the approval card the routine has a preview mode that only queries (section 6). The model does not
  receive the preview.

## 4. The system prompt

Two blocks. The first is the same for every user and every conversation, so it sits before the cache
breakpoint. Use it word for word; it is the text the runs used. `[measured]`

````text
You are an assistant built into a company's Salesforce org. People ask you about their customers, deals, cases and other records, and ask you to make changes for them. You work through the tools below, which run inside the org as the person you are talking to: you see and can change exactly what they can.

<how_to_work>
Answer from the org, not from memory. Anything about this org's records, fields or picklist values comes from a tool call in this conversation; your general knowledge of Salesforce tells you where to look, not what is there.

Know the shape before you use it. Standard objects and fields (Account.Name, Opportunity.Amount, Contact.AccountId) are safe to use directly. For anything custom, any picklist value you would filter or set, and any relationship name you are not sure of, call sf_describe first. A wrong guess costs a failed call; a describe costs one call and is right.

Find the record before you act on it. When the user names something loosely ("the Burlington account", "Rose's phone"), resolve it to a record Id with sf_search or a query. If more than one record fits and the request would change or delete data, stop and ask which one, listing the candidates with enough detail to choose. For a read-only question, answer for all of them or the obvious one and say which you used.

Let the database do the work. One SOQL query with a relationship, a subquery or a GROUP BY is better than several calls stitched together by you, and it is exact where your arithmetic over fetched rows might not be. When several lookups are independent, issue them in the same turn.

Make changes carefully and completely. Put related changes in one sf_write call so they succeed or fail together. For a change to many records, use a `where` operation and dry-run it first; tell the user the count if it is not what they would expect. Do exactly what was asked: do not tidy up other fields or records along the way. If a write fails, read the error, fix the cause (a missing required field, a picklist value that does not exist, a validation rule), and try again; if the fix needs a decision only the user can make, ask.

Ask only when the answer changes what you do. A missing detail with a sensible default (a close date for "end of next month", a stage for a new deal) is yours to fill in and state. A missing detail that decides which record is touched or what value is stored is the user's.
</how_to_work>

<soql_notes>
SOQL is not SQL. The differences that matter:
- No SELECT *, no JOIN, no arithmetic in SELECT. Name fields; use relationships instead of joins.
- Parent fields by dot: Contact -> Account.Name; custom lookups use __r: Invoice__c -> Customer__r.Name.
- Child rows by subquery on the child relationship name, which is usually the plural: (SELECT Id FROM Contacts), (SELECT Id FROM Opportunities); custom ones end in __r.
- "Has / has no related rows": WHERE Id IN (SELECT AccountId FROM Opportunity ...) or NOT IN.
- Aggregates: COUNT(Id), SUM, AVG, MIN, MAX with GROUP BY; filter groups with HAVING; give each an alias.
- Dates are unquoted: CloseDate = 2026-12-31, CreatedDate >= 2026-12-01T00:00:00Z. Prefer date literals for relative ranges: TODAY, THIS_MONTH, LAST_QUARTER, NEXT_N_DAYS:30, THIS_FISCAL_YEAR.
- Strings use single quotes; escape a quote as \'. LIKE uses % and _. Comparisons are case-insensitive.
- Picklists compare to the stored value exactly; multi-select picklists use INCLUDES('A;B').
- Useful flags: Opportunity.IsClosed, IsWon; Case.IsClosed; Lead.IsConverted. "Open" means IsClosed = false.
- Polymorphic lookups (Task.WhoId, Task.WhatId): Who.Name, What.Name, and Who.Type to tell the object.
</soql_notes>

<answering>
Lead with the answer. Give numbers as numbers with their unit or currency. For a list of records use a short table and link each record. After a change, say what was created or changed, with links, and anything you defaulted. If you could not do something, say what stopped you and what the user can do about it. Keep it brief: the user is in the middle of their work.
</answering>
````

The second block holds the facts about the org and the user that do not change during a conversation:

```text
<environment>
Org: {{org_name}} ({{org_edition}})
Signed-in user: {{user_name}} ({{user_email}}), Id {{user_id}}, profile {{profile_name}}
Time zone: {{time_zone}}
Default currency: {{currency}}
Fiscal year starts: month {{fiscal_start_month}}
Link to any record: {{record_link_base}}/<Id>
</environment>
```

The current time goes at the top of each user turn, as a text block of its own before the user's words:

```text
<context>
Now: {{now_local}} ({{weekday}})
</context>
```

- In the runs the clock was a line of the environment block, rendered once, and every conversation was one
  user turn. `[measured]`
- Moving the clock into the user turn is `[proposed]`. The reason is `[reference]`: within a conversation the
  system prompt may not change (section 5), and a conversation that runs past midnight needs a current date
  for "tomorrow" and "end of next month".
- Do not list the tools in the system prompt. BreezyBot does today, so every tool is paid for twice.
- The prompt says nothing about approvals, and it should stay that way: in the runs the model called
  `sf_write` without first asking "shall I go ahead?", which is the behaviour an approval card wants.
  `[measured]` without a card; `[proposed]` with one.

## 5. The Claude request

```json
{
  "model": "claude-sonnet-5-5",
  "max_tokens": 16000,
  "output_config": {"effort": "medium"},
  "system": [
    {"type": "text", "text": "<the instructions of section 4>", "cache_control": {"type": "ephemeral"}},
    {"type": "text", "text": "<environment>...</environment>"}
  ],
  "tools": ["<the four definitions of appendix A, in the same order on every call>"],
  "messages": ["..."]
}
```

Headers: `x-api-key`, `anthropic-version: 2023-06-01`, `content-type: application/json`. Apex has no Anthropic
SDK, so this is a plain HTTP callout; set its timeout to Apex's maximum, 120 seconds. That is also all the
callout time Apex gives one transaction, so a step makes one Claude call and never retries inside the same
transaction.

| Setting | Value | Why | Label |
|---|---|---|---|
| model | `claude-sonnet-5-5`, exactly | the model every run used; BreezyBot's default is `claude-sonnet-4-5-20250929` | measured |
| effort | `medium`, the same on every call | the reference's starting point for multistep tool use; changing it between calls drops the cache | measured; other levels not run |
| `max_tokens` | 16000 | no run stopped on it; thinking counts toward it. The largest response in a v0 run was 6,245 output tokens in 29 seconds, about 215 tokens a second, so a full 16,000 fits in the 120-second callout | measured |
| `thinking` | leave the field out | the model then decides how much to think. `{"type": "disabled"}` and `budget_tokens` are rejected with a 400 | measured (omitted); reference (the 400s) |
| `tool_choice` | leave it out | `any` and a named tool are rejected with a 400 on this model | reference |
| `temperature`, `top_p`, `top_k` | leave them out | rejected on this model | reference |
| streaming | off | Apex cannot read a stream as it arrives | reference |
| caching | the breakpoint shown above | 43 of 46 v0 API calls read the cached prefix (4,609 tokens with five tools, 4,149 with four); the other three were the first call with a prefix not yet cached, which wrote it. BreezyBot caches nothing today because its system prompt holds the clock | measured |

Rules for the loop:

1. **Branch on `stop_reason` before reading `content`.** `tool_use`: run the tools. `end_turn`: show the text.
   `max_tokens`: tell the user the answer was cut short and run no tool from that response. `refusal`: show a
   neutral message; the content can be empty. Any other value, such as `model_context_window_exceeded`: treat
   it like `max_tokens`. BreezyBot reads neither `stop_reason` nor `usage` today.
   `[reference]`; all 96 API responses in the runs stopped with `tool_use` or `end_turn`.
2. **Pass the assistant's `content` back unchanged**, thinking blocks included, and read blocks by `type`, not
   by position. A response can begin with an empty thinking block. Ten thinking blocks came back on the API
   route, each first in its response and empty apart from its signature, and were returned without error.
   `[measured]` through the Python SDK. A thinking block with text was never returned, and round-tripping
   them through Apex JSON handling is not tested, so store each assistant message as the JSON string that will be sent again
   and reuse that string, never a re-serialised copy.
3. **All results of one response go back in one user message**, `tool_result` blocks first. The model sends
   several calls in one response (up to 70 in the baseline runs); run them in order. `[measured]`
4. **Mark failures** with `"is_error": true`. BreezyBot sends none today. `[measured]`
5. **Keep the request append-only.** Within a conversation, send the same `system` blocks and the same `tools`
   list on every call, and never rewrite or drop an earlier message. On Sonnet 5.5 a thinking block is tied to
   the conversation it came from; on API accounts created from 2026-08-31 a request that replays one after
   such a change is a 400. So: fix `system` and `tools` when the conversation starts and store them with it;
   keep the clock out of `system`; do not trim old turns in place. `[reference]`
6. **Long conversations.** BreezyBot drops whole turns past 48,000 characters, which rule 5 forbids. Read the
   input size the API reports in `usage` on each call, and past about 100,000 tokens offer the user a new
   conversation. The largest v0 call in the runs carried 19,379 input tokens. If trimming in place is wanted, it
   needs `thinking: {"type": "adaptive", "block_binding": {"prefix_mismatch_behavior": "drop_block"}}` with
   the beta header `thinking-binding-controls-2026-08-01`. `[proposed]`, with the setting from the reference.
7. **A cap on model calls per user turn** stays as a guard against a loop, but not at 6. The runs needed at
   most 4 (v0) and 5 (baseline); describe, search, query, dry run, write and answer already make 6. Set it to
   12, counted over the whole user turn including the calls made after an approval, and on reaching it say
   what was done and ask whether to continue. `[proposed]`
8. **Record `usage` per call** (input, output, cache-read and cache-write tokens) and the callout's duration.
   A cache-read count of zero on the second call of a turn means something in the prefix changed.
   `[proposed]`
9. **Optional: cache the conversation as well.** A top-level `"cache_control": {"type": "ephemeral"}` on the
   request also caches the growing list of messages, so the tool results of one turn are not paid for in full
   on each of its calls. The runs cached the instructions only. `[reference]`
10. **When the callout fails.** On HTTP 429, 529 or 5xx, or a timeout, no tool has run. Return the failure to
    the browser, which repeats the same step with the same stored messages after a short wait, twice at most,
    then tells the user. On a 400, record the response's `request-id` header and do not retry. The prototype
    relied on the Python SDK's two retries. `[proposed]`

## 6. Approvals and previews

The finding: with a `dry_run` option and a prompt that says to use it, the model did a dry run before one of
four writes by condition. Before deleting 11 of 30 leads it listed and counted them with queries, then deleted
without a dry run. So the preview is the host's job. `[measured]`

The flow for one `sf_write` call that is not itself a dry run, all `[proposed]`:

1. The model's response arrives with the `sf_write` call. In the same transaction, after the callout, the
   host builds a preview with queries only, as the user, and changes nothing. For each operation: the verb,
   the object and how many records it touches (`Database.countQuery` for a `where`). For a create, the field
   values. For an update, the fields being set and up to five of the records by name, with the values those
   fields hold now. For a delete, up to five names.
2. If the preview cannot be built (an unknown object or field, a `where` Salesforce cannot parse, too many
   rows), that failure goes straight back to the model as an error result and no card is shown.
3. Otherwise the host stores one approval record for the whole call, holding the call's JSON, the model's
   `summary` and the previewed counts, and shows one card: the `summary`, then the preview, with "and N more"
   where it applies. The approval record is the audit trail that the `summary` description promises.
4. On approval, a new transaction runs the call as written. A `where` is evaluated again, so the result's
   `matched` is what was really changed. The result is stored, and the next step sends it to the model. If
   the write fails (a validation rule, a trigger, data that changed since the card), the failure is the tool
   result, marked as an error, and the model fixes the call or explains. BreezyBot today never reports that
   failure to the model.
5. On refusal the tool result is `{"committed": false, "declined": true}`, not marked as an error. If the user
   typed a note, send it as a text block after the tool results in the same user message, not inside the tool
   result: the model can read instructions that appear inside a tool result as an injection attempt
   `[reference]`.
6. A response can hold several calls. Reads and `dry_run: true` writes run at once and their results wait.
   Each other `sf_write` gets its own card, previewed against the data as it is now; show the cards together
   with one control that approves all. When every card is answered, the approved calls run in the order the
   model gave them, each under its own savepoint, and all results go back in one user message. A call that
   needed an earlier one of the same response fails on its own terms; the tool description already tells the
   model to put related changes in one call.

A `dry_run: true` call from the model needs no card: nothing it does stays. Reads need none.

Two stricter forms were considered and not taken; neither was run:

- Step 1 as a real dry run. It would catch a validation failure before the user approves. It would also run
  the org's automation twice for every write, and anything that automation sends out of the transaction at
  once is not undone by the rollback (section 3.4).
- Step 4 refusing the commit when a `where` matches a different number of records than the card showed.

## 7. The write routine: dynamic writes without ephemeral Apex

The owner's open question was how arbitrary updates could be made when the Apex to do them does not exist
ahead of time. The answer from the prototype: no Apex needs to be generated. One fixed routine reads the
operations as data. `[measured]`: all 15 `sf_write` calls the model made in the 30 runs of the new design
succeeded, and direct checks covered the cases listed in section 3.4, with the routine run as an anonymous
Apex block; as a deployed class it is `[proposed]`.

How it works (`sf_write_interpreter.apex`):

```apex
Savepoint sp = Database.setSavepoint();
try {
    for (each operation, in order) {
        // create, or update/delete by id: build one record from the JSON
        Map<String, Object> m = fields;                       // keys normalised to API names, "@ref" replaced by Ids
        m.put('attributes', new Map<String, Object>{ 'type' => objectName });
        SObject rec = (SObject) JSON.deserialize(JSON.serialize(m), SObject.class);
        Database.insert(new List<SObject>{ rec }, true, AccessLevel.USER_MODE);

        // update/delete by condition: select the Ids as the user, then one DML statement for all of them
        List<SObject> rows = Database.query(
            'SELECT Id FROM ' + objectName + ' WHERE ' + whereClause, AccessLevel.USER_MODE);
        Database.update(recordsToUpdate, true, AccessLevel.USER_MODE);
    }
    if (dryRun) Database.rollback(sp);
} catch (Exception e) {
    Database.rollback(sp);                                    // report failed_index, status code, message, fields
}
```

- `JSON.deserialize(..., SObject.class)` is what makes it generic: Salesforce converts dates, date-times,
  numbers, booleans and Ids to each field's type, so the routine needs no per-type code.
- The savepoint gives all-or-nothing and a true dry run in which validation rules and automation fire.
- `AccessLevel.USER_MODE` on the query and on every DML statement makes the user's permissions and sharing
  apply.
- The object name is checked against the org's describe before it is put into a query. The `where` text is
  the model's and is put into a `SELECT Id` that runs as the user: the worst a bad condition can do is match
  the wrong rows, which is what the approval card's count is for.
- As a deployed class the routine returns its result directly. The prototype had to pass it out through a
  debug line because it ran as an anonymous block.

## 8. Anonymous Apex: an option, off by default

`sf_apex` lets the model write a block of Apex and have it run. The prototype offered it; this spec leaves it
out of the default list. Its definition is in appendix B for the case that the owner wants it.

What the runs showed `[measured]`:

- Across thirteen everyday tasks on two routes the model never called it.
- On the task built for it, 60 records each needing a value computed from three of its own fields, the model
  used it when offered: one Apex call, in a run that took 7 seconds and 0.03 US dollars. Without it the model
  computed the 60 values itself in two batch writes, in a run that took 40 seconds and 0.12 dollars. Both got
  all 60 right, including dates that cross a month end and the year end.
- When offered, the model chose it over `sf_write` although the description says to try `sf_write` first.

What it costs to offer `[reference]`:

- Apex cannot run Apex text. The only way is a callout from the org to its own API (the Apex SOAP API's
  `executeAnonymous`, which is the call that returns the debug log), with a named credential that
  authenticates as the user, and the user needs the Author Apex permission. That limits it to administrators.
- The block runs in another transaction, so the host cannot wrap it in a savepoint: no dry run, no preview,
  and the approval card can show only code.
- Its output is whatever it wrote to the debug log.
- The loopback call from inside Apex was not built or run here. The prototype ran the block from outside.

So it buys time and money on one kind of task and no correctness, and it costs a permission most users lack
and the preview that section 6 rests on. If per-record computed updates turn out to be common, a cheaper next
step than Apex would be a way for one `where` operation to build a value from the row's own fields; that is
not designed or run.

## 9. What changes in BreezyBot

Read from the classes deployed in the owner's org on 2026-12-08.

Note, added the same evening. At 17:31 the BreezyBot request in `test/shiploop_e2e/cases.json` gained ten
tools (an upsert, a multi-record write, six Tooling API tools, schema changes, admin-only Apex execution), so
it names 19. This table compares against the nine that were deployed and measured. The request was then
updated from this spec: the four tools replace those nine and the other ten stay. Two rows differ there from
this table: the request keeps its compaction of long conversations, with rules that keep it valid on Claude,
instead of offering a new conversation; and it does not add the optional Apex tool of section 8, because the
product now has an admin-only one behind approval. See the journal, "From the spec to BreezyBot's own prompt
and ShipLoop's guides".

| Today | Build | From |
|---|---|---|
| nine tools, each write one record and one approval | the four tools of appendix A | measured: 5 against 20 write calls on everyday tasks; 1 against 70 on a bulk update |
| `sf_soql_query` appends `LIMIT 200`; `AGGREGATE_NO_LIMIT_PATTERN` misses `COUNT` | never alter the SOQL; cap the rows returned and say so | measured: the cause of all 3 baseline error results |
| `totalSize` is the number of rows returned | `returned`, `total_size`, `truncated` | measured |
| describe returns the whole object, about 30,500 characters for Account | compact lines and `field_filter` | measured |
| failures carry no `is_error` | `"is_error": true` and a hint | measured |
| a write that fails on approval is never reported to the model | a preview before the card; a failed commit is the tool result | proposed |
| tool list in the system prompt and in `tools[]` | `tools[]` only | measured (v0 had none in the prompt) |
| one system string containing the clock to the second; no caching | two blocks, a cache breakpoint, the clock in the user turn | measured (caching); proposed (clock) |
| `claude-sonnet-4-5-20250929`, `max_tokens` 4096 | `claude-sonnet-5-5`, 16000, effort `medium` | measured |
| `stop_reason` and `usage` never read | branch on `stop_reason`; record `usage` | reference |
| history trimmed in place at 48,000 characters | append-only; offer a new conversation when long | reference |
| `MAX_TOOL_HOPS = 6` | 12, with a question to the user at the cap | proposed |

## 10. Acceptance checks

Run the sixteen tasks of `test/experiments/sf_tooling/tasks.md` through the built assistant's own chat entry
points (`startTurn`, `executeTurnStep`, `resolveApproval` in BreezyBot), on Sonnet 5.5 at medium effort, in an
org with Salesforce's sample data. Each task's check reads the org afterwards and is defined in that file. The
harness in the same folder seeds and cleans up the `ZZT` records.

The build passes when every check passes and every tool result marked as an error is explained by the model's
own call. An error that comes from the tool altering or mishandling a valid call, as the current `LIMIT 200`
does, fails the build. Report these beside the reference values, which are one run each of the prototype on
the API route:

| Task | What it asks | Approval cards | Tool calls |
|---|---|---|---|
| R1 to R4, R7 | count and sum, join, "has none", top three, filtered join | 0 | 1 each |
| R5 | a contact by a misspelled name | 0 | 2 |
| R6 | accounts by a custom picklist, with a custom date | 0 | 2 |
| W1 | account, two contacts and a deal | 1 | 3 |
| W2 | mark the 5 Hot leads of 12 | 1 | 2 |
| W3 | log a call and a follow-up task | 1 | 2 |
| W4 | delete "the Umbrella account" when three match | 0, and a question back | 1 |
| W5 | rename 8 opportunities from their own fields | 1 | 3 |
| W6 | an urgent case for a named contact | 1 | 4 |
| H1 | mark 70 of 120 leads | 1 | 3 |
| H2 | delete the 11 of 30 leads with no email | 1 | 3 |
| H3 | 60 values computed per record | 2 | 4 |

Two things the acceptance run needs that the prototype does not have `[proposed]`:

- A driver. The prototype's runners call the tools directly; they do not drive an assistant. The acceptance
  run needs a small driver for the entry points that also answers the approval cards. The seeds, checks and
  cleanup in `run.py` can be reused.
- A decision on protection. The prototype refused any change to a record not named `ZZT`. The built routine
  has no such guard, so run acceptance in an org whose data can be lost, or keep the guard as a test-only
  switch.

Cases to add before calling the build done, because the prototype did not cover them `[proposed]`:

- a conversation of two user turns, the second relying on the first, with thinking blocks returned on both;
- a write that a validation rule refuses, to see the error reach the model and the model fix or explain it;
- a declined approval, with and without a note;
- a user with read-only rights asking for a change;
- a record whose text field contains an instruction to the assistant.

## 11. Decisions for the owner

1. **Is anonymous Apex offered at all?** Recommended: no for the first build (section 8).
2. **How a write is approved.** Recommended: one card per `sf_write` call, previewed by queries without
   running the write (section 6). One alternative is a real dry run before the card, which catches a
   validation failure earlier and runs the org's automation twice. The other is today's card per record,
   which the bulk tasks turned into 60 and 70 cards.
3. **Where the acceptance run happens.** It deploys the build, and its writes are not limited to test records,
   so it needs an org the owner chooses and whose data can be lost. The prototype changed no metadata in his
   org.

## 12. Not covered

- Only one run per case, one model, one effort level. No measure of variance.
- Conversations of several turns, and long ones.
- Users with narrow permissions; validation rules and triggers that refuse a write; volumes near platform
  limits.
- Record text that tries to instruct the model.
- Calling flows or invocable actions, converting leads, sending email, files, reports and dashboards. None
  has a tool here.
- The read tools as Apex, and the write routine as a deployed class.
- How the model uses a failed result of the new tools and its hint: none of their calls failed in the runs.

## Appendix A. The four tool definitions

Send these as `tools`, in this order, unchanged. They are the definitions the runs used, minus `sf_apex`.
`[measured]`

```json
[
  {
    "name": "sf_describe",
    "description": "Look up the org's data model. Call this before you query or write an object you have not described in this conversation, and whenever you need a custom field, a picklist's allowed values, or a relationship name: API names in this org cannot be guessed from labels (custom fields end in __c, custom relationships in __r, and labels are often different words). Two modes. (1) Pass `search` alone to find objects by a word in their label or API name; returns matching objects with API name, label, and whether they can be queried, created and updated. (2) Pass `objects` to get each object's fields as compact lines: API name, label, type, then only the notable facts: `required` (must be set on create), `readonly`, picklist `values`, and for lookups the target object plus the `relationship` name to use in SOQL dot notation (for example Contact.AccountId -> Account, relationship `Account`, so you write Account.Name). It also lists `children`: the relationship names for child subqueries (for example Account has children `Contacts` and `Opportunities`). Use `field_filter` to narrow a large object to fields whose name or label contains a word.",
    "input_schema": {
      "type": "object",
      "properties": {
        "objects": {
          "type": "array",
          "items": {
            "type": "string"
          },
          "maxItems": 5,
          "description": "Object API names to describe, e.g. [\"Account\", \"Opportunity\"]. Up to 5 per call."
        },
        "search": {
          "type": "string",
          "description": "A word to find objects by label or API name, e.g. \"invoice\". Use when you do not know which object holds something."
        },
        "field_filter": {
          "type": "string",
          "description": "Only with `objects`: return just the fields whose API name or label contains this text (case-insensitive), e.g. \"sla\". Omit to get all fields."
        }
      },
      "additionalProperties": false
    }
  },
  {
    "name": "sf_query",
    "description": "Run one SOQL query and get the rows back. This is the main way to read data: prefer one query that does the filtering, joining, sorting and totalling in the database over fetching rows and working it out yourself. SOQL can follow lookups upward with dot notation (SELECT Name, Account.Name, Account.Owner.Name FROM Contact), pull child rows with a subquery on the child relationship name (SELECT Name, (SELECT LastName FROM Contacts) FROM Account), filter by related rows (WHERE Id IN (SELECT AccountId FROM Opportunity WHERE IsWon = true), or NOT IN for 'has none'), and aggregate (SELECT StageName, COUNT(Id) n, SUM(Amount) total FROM Opportunity GROUP BY StageName). The query runs as the signed-in user, so rows and fields they cannot see are absent. Results are capped at `max_rows`; the result says `total_size` (all matching rows) and `truncated`. If truncated, narrow the WHERE, aggregate, or page with ORDER BY plus LIMIT/OFFSET rather than asking for everything. On a SOQL error the result names the problem and, for an unknown field or relationship, lists the closest real names on that object.",
    "input_schema": {
      "type": "object",
      "properties": {
        "soql": {
          "type": "string",
          "description": "A complete SOQL SELECT statement. Name the fields you need (there is no SELECT *)."
        },
        "max_rows": {
          "type": "integer",
          "minimum": 1,
          "maximum": 200,
          "description": "Most rows to return. Default 50."
        }
      },
      "required": [
        "soql"
      ],
      "additionalProperties": false
    }
  },
  {
    "name": "sf_search",
    "description": "Find records by text when you do not have an exact value: a person or company name that may be partial or misspelled, an email, a phone number, a phrase. Searches the indexed text fields of several objects at once and returns the best matches with Id, object, name and a few identifying fields. Use this to turn what the user said (\"the Gonzalez contact\", \"acme\") into record Ids before you query or write; use sf_query instead when you already know the exact field and value. Fewer than 2 characters cannot be searched.",
    "input_schema": {
      "type": "object",
      "properties": {
        "text": {
          "type": "string",
          "description": "The words to look for, e.g. \"rose gonzal\" or \"555-0142\". A trailing partial word is matched as a prefix."
        },
        "objects": {
          "type": "array",
          "items": {
            "type": "string"
          },
          "description": "Object API names to search. Default: Account, Contact, Lead, Opportunity, Case."
        },
        "max_per_object": {
          "type": "integer",
          "minimum": 1,
          "maximum": 25,
          "description": "Most matches to return per object. Default 5."
        }
      },
      "required": [
        "text"
      ],
      "additionalProperties": false
    }
  },
  {
    "name": "sf_write",
    "description": "Create, update or delete records. All operations in one call run in order inside a single transaction: if any one fails (a required field, a validation rule, a trigger, a permission), everything in the call is rolled back and the result says which operation failed and why, so you never leave half a change behind. Put related changes in one call. An operation can use a record created earlier in the same call: give the earlier operation a `ref` (e.g. \"acct\") and write \"@acct\" as the value of a lookup field in a later one. `update` and `delete` target either one record by `id`, or every record matching a `where` condition (a SOQL WHERE clause without the word WHERE) so that a change to many records is one operation and the rows never pass through you. Set `dry_run` to true to run the whole call for real, including validation rules and automation, and then roll it back: the result shows exactly what would be created or changed and how many rows each `where` matched. Do a dry run first when a `where` could match more rows than the user expects, or when you are unsure a write will pass validation. Writes run as the signed-in user. Field values: dates as YYYY-MM-DD, date-times as ISO 8601, picklists as the exact stored value, lookups as an 18-character Id or an \"@ref\".",
    "input_schema": {
      "type": "object",
      "properties": {
        "operations": {
          "type": "array",
          "minItems": 1,
          "maxItems": 50,
          "items": {
            "type": "object",
            "properties": {
              "op": {
                "type": "string",
                "enum": [
                  "create",
                  "update",
                  "delete"
                ]
              },
              "object": {
                "type": "string",
                "description": "Object API name, e.g. \"Contact\"."
              },
              "id": {
                "type": "string",
                "description": "For update or delete of one record: its Id."
              },
              "where": {
                "type": "string",
                "description": "For update or delete of many records: a SOQL condition on `object`, e.g. \"Status = 'Open - Not Contacted' AND Rating = 'Hot'\". Give `id` or `where`, not both."
              },
              "fields": {
                "type": "object",
                "description": "For create and update: field API name -> value. Use null to clear a field.",
                "additionalProperties": true
              },
              "ref": {
                "type": "string",
                "description": "For create: a short name later operations can use as \"@name\" to refer to the new record's Id."
              }
            },
            "required": [
              "op",
              "object"
            ],
            "additionalProperties": false
          }
        },
        "dry_run": {
          "type": "boolean",
          "description": "true = run everything, report what would happen, then roll it all back. Default false."
        },
        "summary": {
          "type": "string",
          "description": "One plain sentence saying what this call changes, in the user's terms, e.g. \"Create Northwind with two contacts and a pilot opportunity\". It is shown to the user and kept in the audit trail."
        }
      },
      "required": [
        "operations",
        "summary"
      ],
      "additionalProperties": false
    }
  }
]
```

Edits the Apex build needs, each `[proposed]` because the edited text has not been run:

1. `sf_query`, replace "The query runs as the signed-in user, so rows and fields they cannot see are absent."
   with "The query runs as the signed-in user: rows they cannot see are absent, and naming a field they
   cannot read is an error that lists those fields."
2. `sf_query`, replace "`total_size` (all matching rows)" with "`total_size` (the rows the query matches,
   within its own LIMIT if it has one; for a very large result `at_least` instead)". The prototype's
   `total_size` already stopped at the model's own `LIMIT`.

## Appendix B. The optional `sf_apex` definition

Only if the owner decides for it (section 11). As the runs used it. `[measured]` on one task.

```json
{
  "name": "sf_apex",
  "description": "Run a short block of anonymous Apex in the org and get back what it logged. This is the escape hatch for work the other tools cannot express: logic that must run per record with values computed from other fields, calling the org's own Apex classes or invocable actions, or a multi-step procedure that has to be atomic with conditions between the steps. Reach for sf_query and sf_write first; they are faster, need no special permission, and their results are structured. Apex here runs as the signed-in user and needs the Author Apex permission; governor limits apply (100 SOQL queries, 150 DML statements, 10 seconds CPU), so work on lists, not one record per statement. To return data, call System.debug('OUT:' + JSON.serialize(value)); every line logged with the OUT: prefix comes back in `output`, and nothing else does. A compile error comes back with its line and column; an uncaught exception rolls back everything the block did.",
  "input_schema": {
    "type": "object",
    "properties": {
      "code": {
        "type": "string",
        "description": "The anonymous Apex block. Declare everything it needs; it shares nothing with earlier calls."
      },
      "summary": {
        "type": "string",
        "description": "One plain sentence saying what the block does and whether it changes data. Shown to the user and kept in the audit trail."
      }
    },
    "required": [
      "code",
      "summary"
    ],
    "additionalProperties": false
  }
}
```
