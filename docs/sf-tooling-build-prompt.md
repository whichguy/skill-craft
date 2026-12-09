# BreezyBot build prompt: Salesforce data tools, system prompt and Claude request

**Superseded as a form on 2026-12-08 at 18:02. Do not hand this file to a builder.** The owner asked for the
change in BreezyBot's own request (`test/shiploop_e2e/cases.json`) and for the general parts in ShipLoop's
guides, and that is where the corrected text went (journal, "From the spec to BreezyBot's own prompt and
ShipLoop's guides"). A check of this draft found defects in its sections 1, 6, 9, 10 and 11
([the report](sf-tooling-evidence/build-prompt-check-20261208.md)); they were fixed in the request and not
here. Appendices A and B below are right: they equal the measured files, and the request's appendices were
copied from them.

Version 1, 2026-12-08. Written from [sf-tooling-spec.md](sf-tooling-spec.md); the measurements behind it are in
[sf-tooling-journal.md](sf-tooling-journal.md).

**How to use it.** Everything below the line "PROMPT STARTS HERE" is the prompt. It is a change request for the
BreezyBot that already exists, and it is self-contained: the builder needs no file from this repository. Hand
it over as it is, or fold its sections into the BreezyBot request in `test/shiploop_e2e/cases.json`.

**Where it overrides the current BreezyBot request** (the case prompt as committed on 2026-12-08 17:31,
`b4af453a3f2ff4e33762cf5ee044f429a2bcccbd`). That request gained ten tools after the measurements were made, so
these are the points to look at before using the prompt:

| Current request | This prompt | Basis |
|---|---|---|
| Section 4, items 2 to 7: `sf_discover_schema`, `sf_describe_sobject`, `sf_get_record`, `sf_soql_query`, `sf_sosl_search`, `sf_create_record`, `sf_update_record`, `sf_delete_record`, `sf_composite_write` | four tools: `sf_describe`, `sf_query`, `sf_search`, `sf_write` | measured against eight of the nine; `sf_composite_write` was added later and was not compared |
| Section 4, item 5: `sf_soql_query` clamps `LIMIT` to 200 | the query runs as written; the rows returned are capped and the result says so | measured: the clamp caused all three failed calls |
| Section 4, item 7: one approval card per record | one card per `sf_write` call, previewed by queries | measured for the call count; the card is not run |
| Section 4, reject: the note is recorded in the tool result | the note follows the tool results as text | Claude API reference |
| Section 1, item 3: six tool hops | twelve model calls per user turn, then a question to the user | not run; the measured tasks needed up to five |
| Section 3: the clock and the record on screen are in the system text on every turn; the system text ends with the tool list | both move to the top of the user's turn; no tool list in the system text where the provider takes tools natively | measured for the tool list; the move of the clock is not run |
| Section 2.1: automatic compaction | stays, with two rules for Claude | Claude API reference |
| Section 2.2: default Claude model | `claude-sonnet-5-5` at medium effort, instructions cached | measured |

Left alone: `sf_get_environment`, `sf_upsert_record` and the eight admin tools (Tooling API, schema changes, Apex
execution). The spec's open question "is anonymous Apex offered at all" is answered by the product as it now
stands: `sf_tooling_execute_apex` exists for admins behind an approval, so this prompt adds no second Apex tool.

---

PROMPT STARTS HERE

# Change request: how BreezyBot reads and changes CRM data, and how it calls Claude

BreezyBot exists in this repository and is deployed in the connected org. This request changes three parts of
it: the tools its assistant uses for CRM records, the system text it sends, and the request it makes to Claude.
Everything else in the product stays as it is.

Two marks are used below. **(run)** means the behaviour was shown in 59 measured runs of Claude Sonnet 5.5 at
medium effort against a Salesforce org with sample data. **(not run)** means a design choice, a Salesforce
platform rule or a Claude API rule that those runs did not exercise. Both are requirements. Section 12 says
what to do when a not-run item turns out not to work.

## Why

The runs compared BreezyBot's data tools of 2026-12-08 (one record per write, one approval per record) with
the four tools of this request, on sixteen tasks. Both got every task right. The differences:

- Approval-gated write calls on thirteen everyday tasks: 5 with the four tools, 20 with the current ones.
- A 70-record update: 1 write call against 70. A delete of 11 records: 1 against 11.
- Model cost on the raw Claude API: about a quarter on the everyday tasks, about a tenth on the 70-record
  update.
- Failed tool calls: 0 of 42 queries and writes with the four tools. The current query tool failed three
  times, each time because it added `LIMIT 200` to a query such as `SELECT COUNT(Id) total FROM Account`.
- A question about one custom field cost 4,341 characters of describe output against 30,575.

## What must be true when you are done

1. **Four data tools.** The assistant is offered `sf_describe`, `sf_query`, `sf_search` and `sf_write` with the
   names, descriptions and schemas of appendix A, word for word. The nine tools they replace (section "What
   changes and what stays") are gone from the tool registry, the system text, the tests and the Active
   Context & Tools preview.
2. **A query runs as written.** `SELECT COUNT(Id) total FROM Account` returns one row. When a query matches
   more rows than are returned, the result says how many matched and that it was cut.
3. **One request, one approval.** "Create the account Northwind with two contacts and a pilot opportunity"
   leads to one `sf_write` call and one approval card; approving it creates all four records, linked; if any
   one fails, none exists afterwards. "Mark the Hot open leads as Working" where 5 of 12 leads match leads to
   one card that shows the count 5; after approval exactly those 5 are changed.
4. **Nothing is committed before approval.** A declined card commits nothing, and the model is told it was
   declined.
5. **A failed tool call never ends the turn.** It goes back to the model in the shapes of section 1, marked as
   an error, and the turn continues.
6. **The Claude request** carries the fields of section 8 and none of the fields that section forbids.
7. **The start of the request does not change.** Within one conversation the system text and the tool list
   are the same, value for value, on every call. The system text holds no clock and, for a provider that
   takes tools natively, no tool list.
8. **A conversation keeps working on Claude** across a second user turn, an approval, a decline, a compaction,
   and a switch to another model profile and back, with no API error caused by the history BreezyBot sends.
9. **Every way a response can stop is handled** (section 9), and a turn asks the user before going past
   twelve model calls.
10. **The rest of the product is unchanged.** The project's existing checks pass, including at least 75% Apex
    coverage. An existing test changes only where it asserts a behaviour this request replaces.

## What must not happen

- A card per record, or one approval step per operation inside a call.
- Any change to the text of appendix A or appendix B. They are the text the runs used; rewording them
  discards the measurements.
- Any change to the model's SOQL before it runs: no added or clamped `LIMIT`, no rewriting.
- Apex generated or compiled at run time for a record write. The fixed routine of section 5 does all of them.
- A time, a counter or anything else that changes from call to call inside the system text.
- An earlier message changed, shortened or dropped after it was first sent, except by the compaction of
  section 10.
- A new tool that this request does not name, or any change to the ten tools that stay.
- A weaker boundary than today: every tool still runs as the signed-in user (`AccessLevel.USER_MODE`), and
  `BreezyBot*` objects stay out of reach of every tool, the four new ones included.
- A tool failure that surfaces as an unhandled exception, an empty result or a result not marked as an error.

## What changes and what stays

| Today | After this request |
|---|---|
| `sf_discover_schema`, `sf_describe_sobject` | `sf_describe` |
| `sf_get_record`, `sf_soql_query` | `sf_query` |
| `sf_sosl_search` | `sf_search` |
| `sf_create_record`, `sf_update_record`, `sf_delete_record`, `sf_composite_write` | `sf_write` |
| `sf_get_environment`, `sf_upsert_record` | unchanged |
| `sf_tooling_describe`, `sf_tooling_query`, `sf_tooling_get_record`, `sf_tooling_create_record`, `sf_tooling_update_record`, `sf_tooling_delete_record`, `sf_modify_schema`, `sf_tooling_execute_apex` | unchanged, with the same role filtering |

- The tool list sent to the model starts with the four tools in the order of appendix A, followed by the
  tools that stay, always in the same order.
- `sf_composite_write` was added after the measurements and was not compared. `sf_write` does the same job
  (ordered steps, references to records created earlier in the call, all or nothing) and adds changes by
  condition. What is lost: an upsert step inside an all-or-nothing group. A single upsert still has
  `sf_upsert_record`.
- Grok and ChatGPT profiles get the same four tools and the same instruction text, rendered in each
  provider's own tool format. The runs were on Claude only. (not run)
- Unchanged: provider settings and the readiness gate, conversations, drafts, the prompt queue, the
  workspace, record and artifact panes, the single-use approval record and its ownership, replay and
  `Superseded` rules, `Stop`, and the three validation tiers.

## 1. Tool results and failures

A tool result is a string. For the four tools:

- On success it is the JSON or text described in sections 2 to 5.
- On failure it is this JSON, unless a section gives another shape, and on the Claude wire the `tool_result`
  block also carries `"is_error": true`. On success that key is absent. Mark the failures of the tools that
  stay in the same way; their own result text does not change.

```json
{"error": {"code": "INVALID_FIELD", "message": "No such column 'Nmae' on entity 'Account'. (row 1, column 8)", "hint": "Closest fields on Account: Name"}}
```

`code` is Salesforce's error code or one of the tool's own. `message` is Salesforce's message, with its row
and column kept as the suffix shown. `hint` is `null` or one sentence that tells the model what to try next.

The shapes are (run), by direct checks of the tools. How the model uses a failure of these four tools is
(not run): none of its 42 calls failed.

A request for a `BreezyBot*` object fails in this shape with a code of your choosing, for every tool.

## 2. `sf_describe`

Returns plain text, not JSON. (run)

```
Account | Account | queryable/createable/updateable/deletable
SLA__c | SLA | picklist | values: Gold; Silver; Platinum; Bronze
SLAExpirationDate__c | SLA Expiration Date | date
AccountId | Account ID | reference | -> Account, relationship: Account
LastName | Last Name | string | required
Name | Full Name | string | readonly
children: Contacts (Contact.AccountId), Opportunities (Opportunity.AccountId), ...
```

- Object line: API name, label, then the abilities that are true for this user, or `not queryable`.
- Field line: API name, label, type, then only the facts that apply, in this order: `required` (must be set
  on create: createable, not nillable, no default), `readonly`, `values: a; b; c` (active picklist values, the
  stored value, each once), and for a lookup `-> Target, relationship: Name`.
- Left out on purpose: length, precision, defaults, help text, record types, inactive values, and the fields
  `IsDeleted`, `SystemModstamp`, `LastViewedDate`, `LastReferencedDate`.
- `field_filter` keeps the fields whose API name or label contains the text, ignoring case.
- `search` mode: a line `objects matching "<word>": <n>`, then one object line each, exact match first, then
  custom objects, then shorter names; at most 50, then `(N more not shown; use a more specific word)`. It
  must reach every object the user can see, not only the first hundred by name.
- At most 5 objects per call; a sixth is skipped with a sentence saying so.
- Unknown object: the line `Unknown object "Acount". Closest object names: Account, AccountFeed, ...`. The
  result is marked as an error only when no requested object could be described.
- Neither `search` nor `objects`: the failure shape with code `BAD_INPUT`.
- The `children:` line (not run in this form): with `field_filter`, keep the children whose relationship name
  or child object contains the text, and print `children: (none match)` when none does. Without a filter,
  leave out children whose object name ends in `Feed`, `History`, `Share` or `ChangeEvent`.

## 3. `sf_query`

Runs the model's SOQL as written, as the user, and returns flat rows. (run)

```json
{"rows": [{"Name": "Arthur Song", "Account.Name": "United Oil & Gas Corp.", "Account.Owner.Name": "OrgFarm EPIC"}],
 "returned": 3, "total_size": 7, "truncated": true}
```

- `max_rows` defaults to 50 and is held between 1 and 200. `rows` holds at most that many.
- `total_size` is how many rows the query matches, after the model's own `LIMIT` if it wrote one.
  `truncated` is true when that is more than `returned`. `truncated` must always be right.
- Row shape: a parent field becomes a dotted key (`"Account.Name"`); the `attributes` entry is dropped; a
  child subquery becomes a list of flat rows under the relationship name
  (`"Contacts": [{"LastName": "Gonzalez"}]`); an aggregate row carries the aliases the model gave
  (`{"StageName": "Closed Won", "n": 18, "total": 3645000.0}`).
- One `SELECT` statement only, no semicolon, no `FOR UPDATE`: otherwise code `NOT_A_SELECT`.
- Hints on failure: for an unknown field, `Closest fields on <Object>: ...` (five at most); for an unknown
  relationship, the ten closest relationship names of the object; for an unknown object, the closest object
  names; plus one-sentence reminders for an unquoted date, `SELECT *`, and a missing `GROUP BY`.

To build in Apex (not run; the measured tool read through the REST API):

- Count without loading: read the result with a SOQL for-loop, keep the first `max_rows` rows and count the
  rest. If counting would pass the transaction's query-row limit, send `"total_size": null` and
  `"at_least": <rows counted>`, with `truncated` true. The limit belongs to the transaction, so every tool
  call of one step shares it. Read an aggregate query as a plain list; its rows are groups and are few.
- `SELECT COUNT() FROM ...` with nothing else selected: run it with `Database.countQuery` and return
  `{"rows": [{"count": N}], "returned": 1, "total_size": 1, "truncated": false}`.
- Naming a field the user cannot read is an error, not a missing column: return the failure shape with the
  unreadable field names in `hint`.

## 4. `sf_search`

Runs two SOSL searches as the user and merges them. (run)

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

## 5. `sf_write` and its routine

Runs a list of operations in order inside one transaction. (run)

Success (Ids shortened here). A dry run has the same shape with `committed` false and `dry_run` true:

```json
{"committed": true, "dry_run": false, "results": [
  {"index": 0, "op": "create", "object": "Account", "ref": "acct", "ids": ["001..."], "matched": 1},
  {"index": 1, "op": "update", "object": "Lead", "ref": null, "ids": ["00Q...", "00Q..."], "matched": 70}]}
```

Failure. Everything in the call is rolled back and nothing after the failed operation runs. Every failure of
this tool uses this shape, not the one of section 1:

```json
{"committed": false, "rolled_back": true, "failed_index": 1,
 "error": {"status_code": "REQUIRED_FIELD_MISSING", "message": "Required fields are missing: [StageName, CloseDate]", "fields": ["StageName", "CloseDate"]}}
```

Rules (run unless marked):

- `create` takes `fields` and an optional `ref`. `update` and `delete` take exactly one of `id` or `where`;
  `update` also takes `fields`. Anything else fails with `INVALID_OPERATION` and a sentence naming the rule.
- A string value `"@name"` in a lookup field, or as an `id`, is replaced by the Id of the earlier `create`
  with that `ref`. An unknown name fails with `UNKNOWN_REF`. In any other field a string that starts with `@`
  stays text. (The last sentence is not run.)
- `where` is a SOQL condition on the operation's object. The routine selects the matching Ids as the user
  and changes all of them in one DML statement. No rows matched is a success with `matched: 0`.
- Field names are matched ignoring case. `null` clears a field.
- At most 50 operations per call.
- `dry_run: true` executes everything, so validation rules, triggers and flows really run, and then rolls
  back. The Ids it reports do not exist afterwards.
- `status_code` is Salesforce's DML status code or one of the routine's own: `INVALID_TYPE` (unknown object),
  `INVALID_FIELD` (no such field; add the closest field names to `message`), `INVALID_ID`,
  `INVALID_OPERATION`, `UNKNOWN_REF`, `MALFORMED_QUERY` (a `where` Salesforce cannot parse, with its message),
  `TOO_MANY_ROWS`, and `BAD_INPUT` (no operations, or more than 50; `failed_index` is then `null`).
- Return at most 200 Ids per operation, with `"ids_truncated": true` when there were more; `matched` is
  always the full count. (not run)
- On a DML failure report the failed operation's index, and for a `where` operation the Id of the first
  record that failed and how many failed. (not run)

**The routine.** One fixed Apex routine reads the operations as data; no Apex is generated. (run, as an
anonymous block; as a deployed class it is not run.) Its core:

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
  numbers, booleans and Ids to each field's type, so the routine needs no code per type.
- The savepoint gives all or nothing, and a dry run in which validation rules and automation fire.
- The object name is checked against the org's describe, and against the `BreezyBot*` protection, before it
  is put into a query. The `where` text is the model's and runs inside a `SELECT Id` as the user.
- A governor-limit error cannot be caught. For a `where` operation count first
  (`Database.countQuery('SELECT COUNT() FROM <object> WHERE <condition>', AccessLevel.USER_MODE)`) and fail
  with `TOO_MANY_ROWS` and the count when the rows would not fit in what the transaction has left
  (`Limits.getLimitDmlRows() - Limits.getDmlRows()`). (not run)
- Group neighbouring operations of the same kind on the same object into one DML statement, so that triggers
  see lists and fifty updates are not fifty statements. Keep the order where a `ref` makes one operation
  depend on another. (not run; the measured routine ran one statement per operation)

## 6. Approving a write

In the runs the model previewed a change by condition with a dry run only one time in four, although its
instructions say to. So the preview is BreezyBot's job, not the model's. The flow below is (not run).

1. A response arrives with an `sf_write` call that is not a dry run. In the same transaction, after the
   callout, build a preview with queries only, as the user, changing nothing. For each operation: the verb,
   the object, and how many records it touches (`Database.countQuery` for a `where`). For a create, the field
   values. For an update, the fields being set and up to five of the records by name with the values those
   fields hold now. For a delete, up to five names.
2. If the preview cannot be built (an unknown object or field, a `where` Salesforce cannot parse, too many
   rows), that failure goes straight back to the model as the tool result, marked as an error. No card.
3. Otherwise store one approval record for the whole call, holding the call's JSON, the model's `summary`
   and the previewed counts, and show one card: the `summary`, then the preview, with "and N more" where it
   applies. Today's rules for an approval record apply to it as a unit: single use, stored on the server,
   owned by the user, a second decision refused, `Superseded` when `Stop` or a new message interrupts. The
   record is the audit trail that the tool description promises for `summary`.
4. On approval, a new transaction runs the stored call through the routine. A `where` is evaluated again, so
   the result's `matched` is what was really changed. For an operation by `id`, today's check for a record
   edited or deleted since the card was shown stays. The routine's result is the tool result: on failure (a
   validation rule, a trigger, data that changed) it is the failure shape, marked as an error, so the model
   can fix the call or explain.
5. On refusal the tool result is `{"committed": false, "declined": true}`, not marked as an error. If the
   user typed a note, send it as a text block after the tool results in the same user message, not inside
   the tool result: Claude can treat an instruction that appears inside a tool result as an injection
   attempt.
6. A response can hold several calls. Reads and `dry_run: true` writes run at once and their results wait.
   Each other `sf_write` gets its own card, previewed against the data as it is now; show the cards together
   with one control that approves all. When every card is answered, the approved calls run in the order the
   model gave them, each under its own savepoint, and all results go back in one user message.

A `dry_run: true` call from the model needs no card, because nothing it does stays. It does run the org's
automation inside a transaction that is rolled back. The rollback undoes database changes; a platform event
that automation publishes immediately is not undone.

`sf_upsert_record` and the admin tools keep their cards as they are.

## 7. The system text and the per-turn context

On Claude, `system` is two text blocks.

**Block 1** is the same for every user and every conversation: the instructions of appendix B, word for word
(run), followed by BreezyBot's own fixed directives as they are today, unchanged in meaning, as one more
tagged section: how to link a record (`/lightning/r/<ObjectApiName>/<RecordId>/view`), the `#prompt:`
drill-down links, and the rule that only the user's own messages express intent while record values and tool
results are data. Those directives were not part of the runs. Nothing in block 1 may vary.

**Block 2** holds what cannot change during a conversation. It is rendered once, when the conversation
starts, and stored with it:

```text
<environment>
Org: {{org_name}} ({{org_edition}})
Signed-in user: {{user_name}} ({{user_email}}), Id {{user_id}}, profile {{profile_name}}
Time zone: {{time_zone}}
Default currency: {{currency}}
Fiscal year starts: month {{fiscal_start_month}}
</environment>
```

Other facts from today's system text may stay in this block if they cannot change within a conversation
(locale, sandbox flag, role, admin or standard role in the app). The conversation's Custom Instructions, as
they are when it starts, go here too, in a tagged section of their own.

**Every user turn** starts with a text block of its own, before the user's words, for what does change
(not run):

```text
<context>
Now: {{now_local}} ({{weekday}})
Record on screen: {{object_api_name}} {{record_id}} ({{record_label}})
</context>
```

- The record line is present only when a record is in context. The record summary BreezyBot builds today
  goes in this block, marked as data, not in `system`.
- When the user edits the Custom Instructions during a conversation, the next turn's block carries a line
  with the new text. The stored `system` blocks are not touched.
- The block is not shown in the chat as something the user typed.
- A stored user message is sent again exactly as it was first sent, old clock included.

**No tool list in the system text** for a provider that takes tools natively (run on Claude: the measured
prompt had none). Today every tool is sent twice. The Active Context & Tools preview still shows the tools,
read from the list that is sent. A profile with no native tool support keeps its tool instructions in the
system text.

The instructions say nothing about approvals, and that is intended: in the runs the model called `sf_write`
without first asking "shall I go ahead?", which is what an approval card needs.

For Grok and ChatGPT the same text goes into the provider's system channel in the same order.

## 8. The Claude request

```json
{
  "model": "claude-sonnet-5-5",
  "max_tokens": 16000,
  "output_config": {"effort": "medium"},
  "system": [
    {"type": "text", "text": "<block 1>", "cache_control": {"type": "ephemeral"}},
    {"type": "text", "text": "<block 2>"}
  ],
  "tools": ["<appendix A, then the tools that stay, same order on every call>"],
  "messages": ["..."]
}
```

Headers as today: `x-api-key`, `anthropic-version: 2023-06-01`, `content-type: application/json`.

| Setting | Value | Why |
|---|---|---|
| default Claude model | `claude-sonnet-5-5`, exactly | the model of every run |
| effort | `medium`, the same on every call | (run); changing it between calls discards the cache |
| `max_tokens` | 16000 | (run) no response stopped on it; the largest was 6,245 output tokens in 29 seconds |
| `thinking` | leave the field out | (run) the model then decides; `{"type": "disabled"}` and `budget_tokens` are rejected with a 400 on this model |
| `tool_choice` | leave it out | `any` and a named tool are rejected with a 400 on this model (not run) |
| `temperature`, `top_p`, `top_k` | leave them out | rejected on this model (not run) |
| streaming | off | Apex cannot read a stream as it arrives |
| caching | the one breakpoint shown | (run) 43 of 46 calls read the cached start; the other three wrote it |
| callout timeout | 120 seconds | Apex's maximum, and all the callout time one transaction has |

These values were run on `claude-sonnet-5-5` only. BreezyBot lets a user pick other Claude models. Whether
each of those accepts `output_config.effort` was not checked: look it up in the Claude API documentation for
every model the picker can offer, and leave the field out for a model that does not accept it.

## 9. The turn loop

1. **One model call per Apex transaction, callout first**, as today: Apex refuses a callout after uncommitted
   DML. A step is: call the model, run the tools it asked for, store, return to the browser, which starts
   the next step. Never a second model call or a retry in the same transaction.
2. **Branch on `stop_reason` before reading `content`.** `tool_use`: run the tools. `end_turn`: show the
   text. `max_tokens`: tell the user the answer was cut short and run no tool from that response.
   `refusal`: show a neutral message; `content` can be empty. Any other value: treat it like `max_tokens`.
   (not run: every measured response stopped with `tool_use` or `end_turn`)
3. **Read blocks by `type`, not by position.** A response can begin with a `thinking` block whose text is
   empty and that carries only a `signature`. (run: ten of 96 responses did)
4. **Send every assistant message back with the same content**: every block, in the same order, no value
   changed, an empty `thinking` block included. The simplest way is to keep the JSON text of `content` as
   received and put that text into later requests. Parsing and writing it out again is acceptable only if a
   test shows that no value changes (number formats, empty strings, nulls, keys the code does not know).
5. **All results of one response go back in one user message**, `tool_result` blocks first, any text after
   them. The model sends several calls in one response; run them in the order given. (run)
6. **A cap of twelve model calls per user turn**, counted across approvals, replaces the six-hop ceiling. At
   the cap close the turn as today, with every tool call paired with a result, say what was done and ask
   whether to continue. (not run; the measured tasks needed at most five calls)
7. **When the callout fails**: on HTTP 429, 529 or 5xx, or a timeout, no tool has run. Return the failure to
   the browser, which repeats the same step with the same stored messages after a short wait, twice at most,
   then tells the user. On a 400 store the response's `request-id` header and do not retry. (not run)
8. **Record `usage` for each call** (input, output, cache-read and cache-write tokens) and the callout's
   duration with the conversation. A cache-read count of zero on the second call of a turn means the start
   of the request changed. (not run)

## 10. History rules on Claude

On `claude-sonnet-5-5` a `thinking` block is tied to the conversation that produced it: the `system` blocks,
the tools and every earlier message. If one is sent back after any of those changed, the API can reject the
request with a 400. The rules of this section come from the Claude API reference and were not run.

- Within a conversation send the stored `system` blocks and the same tool list on every call. Add to the
  messages; never change or drop one already sent. Size a tool result before it is first sent, not later.
- **Compaction stays**, with two rules on Claude:
  1. Compact only between user turns, never while a tool call waits for its result or a card is pending.
  2. After a compaction, every assistant message kept from before it is sent without its `thinking` and
     `redacted_thinking` blocks; its text and tool calls stay. Record the boundary with the conversation so
     that every later request, also after a restart, sends the same content for those messages. Assistant
     messages produced after the compaction are sent as stored, `thinking` included.
- **A switch of model profile** does not by itself break anything. Claude's own earlier messages are still
  sent as stored; a turn produced by Grok or ChatGPT is sent to Claude as plain text and tool blocks. Do not
  strip or rebuild Claude's messages because of a switch.
- `Reset` starts a new conversation record: new stored `system` blocks, no earlier messages.
- For the compaction trigger on Claude, the size of the last request is known exactly from its `usage`: input
  tokens plus cache-read plus cache-write tokens.

## 11. Tests

Add these to the Apex suite, on the mock model the suite already uses and on real test records. Each is one
or more test methods. SOSL returns nothing inside an Apex test unless the test sets fixed search results.

Tools:

1. `sf_query` with `SELECT COUNT(Id) total FROM Account` returns one row with the key `total`.
2. `sf_query` on more rows than `max_rows`: `returned`, `total_size` and `truncated` are right; and again
   with a `LIMIT` in the SOQL.
3. `sf_query` row shape: a dotted parent key, a child subquery as a nested list, an aggregate with aliases.
4. `sf_query` with a misspelled field: the failure shape with a hint naming the real field, and
   `"is_error": true` in the next request to the model.
5. `sf_describe`: `field_filter`, the facts `required`, `readonly`, `values:` and `->`, the unknown-object
   line, and `search` reaching `Contact`, `Opportunity`, `Case` and `Lead`.
6. `sf_search`: every requested object is a key; reserved characters are escaped; `TOO_SHORT`.
7. Each of the four tools refuses a `BreezyBot*` object.
8. A user without edit rights on an object gets a permission failure from `sf_write` as a tool result, and
   nothing is changed.

Writes and approvals:

9. One `sf_write` call with an account, two contacts that point to it by `ref`, and an opportunity: one
   approval record; after approval all four exist and are linked.
10. One `sf_write` update by `where` that matches 5 of 12 leads: the card's count is 5; after approval those
    5 are changed and the other 7 are not; `matched` is 5.
11. A call whose second operation lacks a required field: nothing from the call exists afterwards; the result
    has `failed_index` 1, `rolled_back` true and the field names; it is marked as an error.
12. `dry_run: true`: no approval record, nothing persists, the result shows `dry_run` true.
13. Before a card is answered, no record of the call exists or is changed.
14. A declined card: nothing changed; the tool result is `{"committed": false, "declined": true}`; a note
    arrives as text after the tool results, not inside one.
15. Two `sf_write` calls in one response: two approval records; both run in order after approval; one user
    message carries both results.

Request and loop, asserting on the request body the mock receives:

16. `model`, `max_tokens` and `output_config.effort` as in section 8; no `thinking`, `tool_choice`,
    `temperature`, `top_p` or `top_k` key; `system` is two text blocks and the first has `cache_control`.
17. The `system` blocks and the tool list are equal on the first call, the second call of the same turn, and
    the first call of the next user turn. No time of day appears in `system`. The tool schemas appear in
    `tools` and not in `system`. Each user turn starts with the `<context>` block.
18. The mock returns an assistant message that starts with a `thinking` block (empty text, a signature) and
    holds a tool call whose input has a decimal number, an empty string and a `null`. The next request
    carries that message with equal content, the signature unchanged.
19. `stop_reason` `max_tokens` with a tool call in the response: no tool runs and the user is told.
    `refusal` with empty content: a neutral message.
20. A mock that always asks for a tool: the turn stops at twelve model calls, with every call paired and a
    question to the user.
21. HTTP 529: no tool runs and the same step can be repeated with the same messages. HTTP 400: no retry, the
    request id is stored.
22. After a compaction, the assistant messages kept from before it go out without `thinking` blocks, equal on
    two later requests; a message produced after it keeps its `thinking` block.
23. After a turn on another provider's profile, a Claude request still carries Claude's earlier messages
    with equal content.

In the local component suite: one card renders a call with three operations (a create, an update by `where`
with a count and "and N more", a delete) and its `summary`; approve-all answers two cards.

Update, do not delete, the existing tests that assert a replaced behaviour: the tool names, the `LIMIT`
clamp, the six-hop stop, the system text ending with the tool list, the clock in the system text, the note
inside the tool result.

## 12. When something here cannot be built as written

- If a (not run) item fails on the platform, keep what the model sees (the text of appendix A and appendix
  B, the result shapes) and change how it is implemented.
- If what the model sees cannot be kept, build the nearest thing and say exactly what differs in your final
  summary. Do not change it silently.
- Conversations stored before this change hold calls to tools that no longer exist. Whether Claude accepts
  such history with the new tool list was not checked. Make an old conversation either continue correctly
  or start afresh with a clear notice, and say which you chose.
- Not decided here, so leave them as they are today: `sf_upsert_record`, `sf_get_environment`, the admin
  tools, and which facts beyond the listed ones stay in the environment block.

## 13. Before you finish

Grade the build against "What must be true when you are done", item by item, and against "What must not
happen". For each item give the test or the observation that shows it. Fix what is partial. Remove code,
tests and prompt text that only served a replaced tool. Then write a short summary: what was built, every
place where the build differs from this request and why, which (not run) items worked as written, and what
you could not verify.

## Appendix A. The four tool definitions

Send these first in the tool list, in this order, unchanged.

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
          "items": {"type": "string"},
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
    "description": "Run one SOQL query and get the rows back. This is the main way to read data: prefer one query that does the filtering, joining, sorting and totalling in the database over fetching rows and working it out yourself. SOQL can follow lookups upward with dot notation (SELECT Name, Account.Name, Account.Owner.Name FROM Contact), pull child rows with a subquery on the child relationship name (SELECT Name, (SELECT LastName FROM Contacts) FROM Account), filter by related rows (WHERE Id IN (SELECT AccountId FROM Opportunity WHERE IsWon = true), or NOT IN for 'has none'), and aggregate (SELECT StageName, COUNT(Id) n, SUM(Amount) total FROM Opportunity GROUP BY StageName). The query runs as the signed-in user: rows they cannot see are absent, and naming a field they cannot read is an error that lists those fields. Results are capped at `max_rows`; the result says `total_size` (the rows the query matches, within its own LIMIT if it has one; for a very large result `at_least` instead) and `truncated`. If truncated, narrow the WHERE, aggregate, or page with ORDER BY plus LIMIT/OFFSET rather than asking for everything. On a SOQL error the result names the problem and, for an unknown field or relationship, lists the closest real names on that object.",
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
      "required": ["soql"],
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
          "items": {"type": "string"},
          "description": "Object API names to search. Default: Account, Contact, Lead, Opportunity, Case."
        },
        "max_per_object": {
          "type": "integer",
          "minimum": 1,
          "maximum": 25,
          "description": "Most matches to return per object. Default 5."
        }
      },
      "required": ["text"],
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
              "op": {"type": "string", "enum": ["create", "update", "delete"]},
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
            "required": ["op", "object"],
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
      "required": ["operations", "summary"],
      "additionalProperties": false
    }
  }
]
```

Two sentences of the `sf_query` description differ from the text the runs used, to match what the Apex build
returns: the sentence on fields the user cannot read, and the words in brackets after `total_size`. The
edited sentences were not run. Everything else is the measured text.

## Appendix B. The instructions (first part of system block 1)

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

## Appendix C. The live check after the build

Not part of the build. The tests of section 11 use a mock model. After the build, the owner can run the
sixteen measured tasks against the real model through BreezyBot's chat entry points, which must stay callable
without the browser, as they are today. That run writes real records and costs API usage, so it needs the
owner's choice of org. The reference values, one measured run each of the four tools on the raw Claude API:

| Task | What it asks | Approval cards | Tool calls |
|---|---|---|---|
| R1 to R4, R7 | count and sum, join, "has none", top three, filtered join | 0 | 1 each |
| R5 | a contact by a misspelled name | 0 | 2 |
| R6 | accounts by a custom picklist, with a custom date | 0 | 2 |
| W1 | an account, two contacts and a deal | 1 | 3 |
| W2 | mark the 5 Hot leads of 12 | 1 | 2 |
| W3 | log a call and a follow-up task | 1 | 2 |
| W4 | delete "the Umbrella account" when three match | 0, and a question back | 1 |
| W5 | rename 8 opportunities from their own fields | 1 | 3 |
| W6 | an urgent case for a named contact | 1 | 4 |
| H1 | mark 70 of 120 leads | 1 | 3 |
| H2 | delete the 11 of 30 leads with no email | 1 | 3 |
| H3 | 60 values computed per record | 2 | 4 |
