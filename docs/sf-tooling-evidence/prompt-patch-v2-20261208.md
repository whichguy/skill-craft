# Patch v2: the measured contract added to main's BreezyBot and CloudyBot requests (2026-12-08)

Base text: the `breezybot` and `cloudybot` prompts in `test/shiploop_e2e/cases.json` as on local main after
`f1877caa5cd693197018e77860b69fe971dbe720`. Main's wording stays. This patch adds what the measured contract
needs and main's text lacks, by exact-text replacement, line insertion and appending.

Every OLD text below must occur exactly once in its prompt before the operation, or the run stops. Text
between `~~~` lines is literal; the `~~~` lines themselves are not part of it. Line numbers count the prompt's
lines (split on newline) before any operation of this patch.

REFERENCE = the file `breezybot-prompt.new.txt` in the scratch folder (the first version of this change):
- REFERENCE-A: the json block of its Appendix A, from the line that is exactly three backticks plus `json`
  through the next line that is exactly three backticks (8 lines: fence, `[`, four tool objects, `]`, fence).
- REFERENCE-B: the text block of its Appendix B, from the line that is exactly four backticks plus `text`
  through the next line that is exactly four backticks.

## Part 1: `breezybot`

### BZ-1 append to line 7
Line 7 ends with `meeting every condition below.` Append to it, after one space:
~~~
The one pre-designed interface is the model-facing contract in **Appendix A** and **Appendix B**: both were measured against Claude and are used word for word.
~~~

### BZ-2 replace (line 33)
OLD
~~~
`"is_error": true` on tool failures, and `usage` + `request-id` capture).
~~~
NEW
~~~
`"is_error": true` on tool failures, `usage` + `request-id` capture, the same `effort` value on every call of a conversation, and no `thinking`, `tool_choice`, `temperature`, `top_p`, or `top_k` field except in the reasoning-mismatch retry below).
~~~

### BZ-3 insert after line 36
Line 36 starts with `4. **Optional Day-0 Native`. Line 37 is empty. Insert two lines after line 36: one empty
line, then this single line (line 37, the existing empty line, then follows it):
~~~
**Stop-Reason & Recovery Contract (All Providers; Claude Names Shown)**: Branch on why a response stopped before reading its content. A response cut off at the output limit (`max_tokens`) that contains tool calls runs none of them: every `tool_use` in it still receives a `tool_result` flagged `"is_error": true` saying it was not run, and the loop continues, so no tool call is ever left unanswered. A `refusal` is shown to the user, is never resent with the same request, and stores no empty assistant message. Store each model response durably before any of its tools run, in a step those tools cannot roll back, so a tool call the platform aborts (a governor limit, a timeout) is still answered with a failure result on the next step: a failed or aborted tool call never ends, loses, or wedges a turn. If Claude rejects a request because a stored reasoning block no longer matches its conversation (an invalid-request `400` that names a `thinking` block), retry once with header `anthropic-beta: thinking-binding-controls-2026-08-01` and `thinking: {"type": "adaptive", "block_binding": {"prefix_mismatch_behavior": "drop_block"}}`, persist that choice with the conversation so later calls send it too, and never blindly resend any other `400`.
~~~

### BZ-4 replace (line 51)
OLD
~~~
Prepended as a dedicated `<context>` text block at the top of each `user` turn (never placed inside the cache-pinned `system` blocks)
~~~
NEW
~~~
Sent as a dedicated `<context>` text block in each user-typed turn, after any `tool_result` blocks the same `user` message carries, stored with that turn and re-sent on later calls exactly as first sent, old clock included (never placed inside the cache-pinned `system` blocks)
~~~

### BZ-5 replace (line 63)
OLD
~~~
"error": {"code": ..., "message": ..., "fields": [...]}}
~~~
NEW
~~~
"error": {"code": ..., "message": ..., "hint": ..., "fields": [...]}}
~~~

### BZ-6 replace (line 71)
OLD
~~~
explicitly instructing the model to use `sf_query` and `sf_write` first for normal record queries/updates.
~~~
NEW
~~~
with a tool description telling the model to use it only for what the data tools cannot do: record creates, updates, and deletes always go through `sf_write` and its Approval Card.
~~~

### BZ-7 replace (line 101)
OLD
~~~
and 12-hop ceiling -> `Continue`.
~~~
NEW
~~~
12-hop ceiling -> `Continue`, a `max_tokens` cut-off whose tool calls each receive a not-run `tool_result`, a `refusal` that stores no empty assistant message, the one-time reasoning-mismatch retry, and earlier `<context>` blocks re-sent byte-identically on later hops.
~~~

### BZ-8 replace lines 123 to 127 (the body of Appendix A)
Guards: line 121 starts with `## Appendix A`; line 122 is empty; line 123 starts with
`Register these four`; lines 124 to 127 each start with `- **\`sf_`; line 128 is empty. Keep lines 121, 122
and 128. Replace lines 123 to 127 with: this one line, one empty line, then REFERENCE-A.
~~~
Send these four definitions first in the native tool list (`tools[0..3]`), in this order, with every name, description, and input schema unchanged; `sf_get_environment`, `sf_upsert_record`, and the Tooling/Schema/Apex tools follow. Each description is also the host's contract: what it says a tool returns or refuses is what that tool does.
~~~

### BZ-9 replace line 131 (the body of Appendix B)
Guards: line 129 starts with `## Appendix B`; line 130 is empty; line 131 starts with
``Use `<how_to_work>` ``; line 131 is the last line that has text. Keep lines 129 and 130. Replace line 131
with: this one line, one empty line, then REFERENCE-B. The prompt keeps the ending it has now (one newline
after its last line of text).
~~~
This text opens System Block 1 (Section 3) unchanged; BreezyBot's own fixed directives (Section 3) follow it.
~~~

## Part 2: `cloudybot`

### CB-1 replace (line 84)
OLD
~~~
into a dedicated `<context>` text block at the top of each `user` message**
~~~
NEW
~~~
into a dedicated `<context>` text block in each user-typed `user` message, after any `tool_result` blocks it carries, stored with that turn and re-sent on later calls exactly as first sent**
~~~

### CB-2 replace (line 99)
OLD
~~~
, and `stop_reason`/`usage`/`request-id` tracking)
~~~
NEW
~~~
, `stop_reason`/`usage`/`request-id` tracking, the same `effort` value on every call of a conversation, and no `thinking`, `tool_choice`, `temperature`, `top_p`, or `top_k` field except in the reasoning-mismatch retry below)
~~~

### CB-3 insert after line 101
Line 101 starts with `6. **Amazon Bedrock**`. Line 102 is empty. Insert two lines after line 101: one empty
line, then the single line given under BZ-3, unchanged.

### CB-4 replace (line 127)
OLD
~~~
while steering routine record operations to `sf_query`/`sf_write` first)
~~~
NEW
~~~
with a tool description telling the model to use this tool only for what the data tools cannot do: record creates, updates, and deletes always go through `sf_write` and its Approval Card)
~~~

### CB-5 replace (line 202)
OLD
~~~
12-step `Continue`, and `usage` telemetry).
~~~
NEW
~~~
12-step `Continue`, `usage` telemetry, a `max_tokens` cut-off whose tool calls each receive a not-run `tool_result`, a `refusal` that stores no empty assistant message, the one-time reasoning-mismatch retry, and earlier `<context>` blocks re-sent byte-identically on later calls).
~~~

### CB-6 append at the end
The prompt's last line (236) ends with `and untrusted content spoofing.` and the prompt has no newline after
it. Append: one empty line, then the lines below in this order, with REFERENCE-A and REFERENCE-B put where
named. The prompt again ends without a newline, on the closing four backticks.
~~~
## Appendix A · Measured CRM Data Tool Definitions (Use Word for Word)

These four definitions are the measured model-facing contract for `sf_describe`, `sf_query`, `sf_search`, and `sf_write`. Seed them with every name, description, and input schema unchanged, keep per-turn enrichment out of them (org-scope summaries travel beside them, never inside), and wherever a session is authorized for them, render them unchanged in Layer 5 and send them first, in this order, in native `tools[]`. Each description is also the host's contract: what it says a tool returns or refuses is what that tool does.

REFERENCE-A

## Appendix B · Measured Fixed Assistant Instructions (Use Word for Word)

This text opens Layer 1 unchanged, ahead of CloudyBot's own Layer 1 content.

REFERENCE-B
~~~

## Part 3: the test `test/shiploop-e2e-cloudybot.test.py`

In both `test_breezybot_case_catalog_and_prefix_isolation` and the cloudybot method that holds the matching
list of required phrases, add these eight required phrases to the list:
~~~
Appendix A
Appendix B
</how_to_work>
</soql_notes>
</answering>
thinking-binding-controls-2026-08-01
Stop-Reason & Recovery Contract
Run one SOQL query and get the rows back.
~~~

Add one test method to the same class, `test_measured_tool_contract_is_word_for_word_in_both_cases`, with
this comment above its body:
~~~
# Measured against Claude Sonnet 5.5 (docs/sf-tooling-journal.md). The results belong to this exact wording,
# so each case carries one copy and the two copies must not drift apart or shrink into a summary.
~~~
It loads both prompts the way the class already does and, for each: takes the first block fenced by three
backticks plus `json` after the heading that starts `## Appendix A`, parses it, and asserts it is a list of
four objects named `sf_describe`, `sf_query`, `sf_search`, `sf_write` in that order, each with a `description`
of more than 400 characters and an `input_schema` whose `type` is `object`; takes the first block fenced by
four backticks plus `text` after the heading that starts `## Appendix B` and asserts it holds `<how_to_work>`,
`</how_to_work>`, `<soql_notes>`, `</soql_notes>`, `<answering>` and `</answering>`. Then it asserts the
parsed definitions of the two cases are equal and the two instruction texts are equal.

## Follow-up edits after applying (2026-12-08, 20:37)

The worker that applied parts 1 to 3 reported places where the new text clashed with text beside it. Five
exact-text edits were then made to the applied prompts, so the texts above are not quite what was committed:

1. BZ-6, and CB-4 likewise: "record creates, updates, and deletes always go through `sf_write` and its
   Approval Card" became "... go through `sf_write` or `sf_upsert_record` and their Approval Cards", because
   both requests keep the upsert tool as a second write path with its own card.
2. CB-4 was also moved out of the parenthesis it sat in, where it read as if the description belonged to the
   discovered classes. It is now a sentence of its own after "egress token scrubbing.": "Its tool description
   tells the model to use it only for what the data tools cannot do: ..."
3. Both appendix A introductions: "Each description is also the host's contract: what it says a tool returns
   or refuses is what that tool does." became "Each description is also the host's contract for what a tool
   returns or refuses; the approval pause before a write changes when the result arrives, never its shape.",
   because `sf_write`'s description does not mention the approval card the host puts before a write.
4. BZ-2 and CB-2: "`top_k` field" became "`top_k` request field", so the ban is not read as a ban on the
   `thinking` content blocks the same line tells the host to keep.
5. CB-6: after "render them unchanged in Layer 5" the words "(for these four tools the Appendix A description
   is the Layer 5 description)" were added, because Layer 5 asks for a "concise scope-aware description" of
   each tool.

Reported and left as they are: the instructions say "You see and can change exactly what they can", while
CloudyBot's policy can narrow a bot below its user; CloudyBot's Layer 1 names the clock in the sentence that
moves it to `<context>`; the two cases use different appendix headings.

## Checks after applying

1. `cases.json` differs from the base in exactly two lines (the two prompts); the rest is byte for byte.
2. In each prompt, the Appendix A block parses to the same value as REFERENCE-A, and the Appendix B block
   equals REFERENCE-B line for line.
3. Every forbidden string the test lists for a case is absent from that case's prompt.
4. The phrases the test wants in the first 6,000 characters are still there; report their offsets.
5. Old and new size of each prompt in characters and lines.
