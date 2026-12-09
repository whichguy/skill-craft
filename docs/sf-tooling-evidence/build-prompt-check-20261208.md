# Check of the first build-prompt draft (2026-12-08, 18:00 to 18:10 PST)

A fresh Opus agent read `docs/sf-tooling-build-prompt.md` as the builder and against the spec, the BreezyBot request of that hour and the Claude API reference bundled with Claude Code. This is its report, word for word except that two local file paths are shortened. The draft it checked was superseded the same evening: its findings were applied to the text that went into the BreezyBot case prompt (see `docs/sf-tooling-journal.md`). The script it names (`part1.py`) was a scratch file and is not kept; the equality of the copied tool definitions and instructions was checked again when they were copied into the case prompt.

REPORT: check of docs/sf-tooling-build-prompt.md

PART 1: COPIED TEXT. Both blocks are equal to their sources, so I repaired nothing.
Script: part1.py (a scratch file)
- Appendix A: the parsed JSON equals tools.v0.json minus `sf_apex`, with exactly the two `sf_query` replacements. Each old sentence occurred once in the source. Key order matches too. One note: the block's text is not byte-identical to a 2-space `json.dumps` (it writes small objects and arrays inline, e.g. `{"type": "string"}`), but the parsed values are identical, so no repair was due.
- Appendix B: equals system_prompt.v0.md with the `<environment>` block removed, after stripping leading and trailing whitespace. It is also exactly what run_api.py `v0_system()` sent as block 1 in the runs.
- No file was edited. The only file I wrote is the scratch script.

Confidence labels: High / Med / Low.

PART 2: AGAINST THE SPEC

1. Line 39 ("shown in 59 measured runs") and lines 46-47 ("the four tools of this request, on sixteen tasks") overstate what was run. High.
   - The new design ran in 30 runs. 29 of them offered five tools, `sf_apex` included. The four-tool set (`v0-noapex`) ran once (H3) (journal round 2 table; the "Review of the spec" section already corrected "59 runs").
   - The tool list the build will actually send was never run: 4 new tools plus 10 kept ones (14 for admins). It includes `sf_tooling_execute_apex`.
   - Journal F7: "With `sf_apex` offered, the model chose it over `sf_write`". So for admins the model may route writes through Apex and skip section 6's preview.
   - Neither the prompt body nor its `(run)` marks say any of this.
2. The spec's long-conversation rule is dropped (spec section 5 rule 6: "past about 100,000 tokens offer the user a new conversation"; trimming needs `drop_block`). Section 10 replaces it with compaction plus stripping thinking. Med.
   - The strip itself is supported: causes.md / preserved-thinking-migration.md say "strip the `thinking` and `redacted_thinking` blocks from the retained turns ... deterministic".
   - What is lost is any size bound. See 27 (Apex heap).
3. Spec rule 9 (optional caching of the conversation) is dropped. prompt-caching.md calls an explicit system breakpoint plus top-level automatic caching "The robust combination for agent loops". Cost only. Low.
4. The spec's dry-run caveat "email or queued jobs started by automation were not tested" (section 3.4) is dropped. Lines 349-351 keep only the platform event. Med-Low.
5. Block 2 (lines 368-376) drops the spec's and the measured prompt's line `Link to any record: {{record_link_base}}/<Id>`. Nothing marks this as a change from what was run. Med-Low.
6. Lines 454-457 weaken spec rule 2, which says to reuse the stored JSON string, "never a re-serialised copy". The prompt allows re-serialising if a test passes. The reference agrees with the spec: "Store and echo wire bytes; never rebuild history from a domain model". Med.
7. The spec's acceptance contract is gone. Med.
   - Spec section 10: "The build passes when every check passes", plus the rule on error results. Appendix C makes the live run optional.
   - Dropped cases from the spec's "Cases to add": a record whose text instructs the model (no test at all); a validation-rule refusal (test 11 uses a missing required field); a decline without a note.
8. `(run)` marks that the spec or journal do not support. Med-High.
   - Line 145: `sf_describe` is "(run)", and line 209: `sf_search` is "(run) as the user". Both read tools ran through REST from outside the org; only section 3 says "not run" for the Apex build.
   - Line 160 "each once" is spec `[proposed]`. Line 193 "ten closest" is `[proposed]`.
   - Lines 251-252 "Every failure of this tool uses this shape" is `[proposed]`.
   - Lines 272-275: the status-code list (`MALFORMED_QUERY`, `TOO_MANY_ROWS`, `BAD_INPUT` with null index, `INVALID_FIELD` hint) is unmarked, so it reads as run. Journal F8: "its own error codes were not exercised".
   - Line 432 puts `(run)` on the row that says `disabled`/`budget_tokens` are rejected. The spec labels those 400s "reference".
   - I found no case of the reverse (a "not run" item that was actually measured).
9. Additions not in the spec, and their support:
   - `FOR UPDATE` (line 191): request section 4.5, "rejecting non-`SELECT`, `FOR UPDATE`".
   - "not only the first hundred" (line 165): request section 4.2, "never cutting off alphabetically at the first 100".
   - `BreezyBot*` refusal by all tools (lines 95, 141): request section 4 header, "shield all internal `BreezyBot*` ... records from tool queries, describes, searches, reads, and writes".
   - Block 1 directives (lines 360-363): request section 3 item 1.
   - Record summary in `<context>` (lines 392-393): request section 3 item 2, "active Record Page / Utility Bar record summary ... delimited strictly as data".
   - Custom Instructions changes sent as a later line (line 394): the reference, "afterwards send only deltas, as a new appended message".
   - Reset as a new record (line 487): the reference, "a user-invoked reset that starts a new conversation".
   - Model switch (lines 484-486): causes.md, "Turns from a non-Claude model do not invalidate earlier thinking ... stop stripping".
   - Usage sum (line 488): prompt-caching.md, "Total prompt size = `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`".
   - Sizing results before sending (line 477): "Size old messages before they are sent, never after."
   - Same tools for Grok and ChatGPT (line 116): consistent with request section 6.2.2's parity, but not in the spec.
   - No source in either: the effort look-up per model (lines 439-441) and the handling of old conversations (lines 560-562).

PART 3: AGAINST THE CURRENT BREEZYBOT REQUEST

Checked and correct:
- Section 4 items 2 to 7 name the nine replaced tools; the request has 19 tools today.
- The 9 replaced / 10 kept split is right. The pre-measurement request (3a93756f1) had exactly the measured nine, including `sf_get_environment`.
- Item 5's LIMIT clamp, section 1 item 3's six hops, section 3's clock and record context in the system text with the tool manifest last, section 2.1's compaction, and the reject note "recorded in `tool_result`" are all as the prompt says.
- The commit b4af453a3 is dated 17:31:28 on 2026-12-08, as the owner's note says.

10. Owner's table, line 18: "Section 4, item 7: one approval card per record" is wrong about the current request. Its `sf_composite_write` stages one card per 1..25-step graph: "validating `1..25`-step `sf_composite_write` ... Persist an immutable ... single-use Approval Proposal displaying ... graph summary". High.
11. Which BreezyBot will the builder actually find? Med (I cannot see the builder's repo).
    - Line 35 says it "exists in this repository and is deployed". Lines 61, 94 and 107-108 assume the 19-tool product.
    - The journal (round 0) read 9 tools deployed. The 19-tool request was committed after the measurements.
    - If the repo is the 9-tool version, the "ten tools that stay" do not exist, and "no new tool this request does not name" contradicts building them. The builder would have to ask.
12. Smaller mislabels. Low.
    - "eight admin tools" (lines 25, 108): request item 8 makes only Tooling create/update/delete admin-only. The three Tooling read tools are not.
    - Request section 2.2 names no default Claude model ID.
    - Request section 4 header requires "`errorCode` + actionable guidance"; the new shape uses `code`/`hint`, and the owner's table does not list this.
13. Context-overflow recovery is left contradictory. High.
    - Request sections 2.1 and 6.2.2 require compaction "automatically if a provider returns a context-window / prompt-too-long error" and test "context-overflow auto-recovery".
    - Prompt line 465: "On a 400 ... do not retry". Line 479: compact "only between user turns".
    - An overflow in the middle of a turn has no defined path.
14. The compaction call itself is unspecified, and on Claude it is likely to fail. High-Med.
    - Request section 2.1: compaction is "a standalone tool-free summarization call using the conversation's active verified Model Profile", passing "the oldest complete atomic turn groups".
    - Sending earlier assistant turns with their thinking blocks under another `system`, without `tools`, and starting mid-history is a prefix edit. On an enforced account that is a 400 ("bound to a different conversation").
    - It is also a second model call, which line 445 forbids in the same transaction ("Never a second model call").
    - Section 10 covers only what is sent after a compaction, not the compaction request.
15. `sf_describe` drops the external-ID fact that the kept `sf_upsert_record` needs. Med-High.
    - Request section 4.3 requires "required/external-ID flags"; `sf_upsert_record` works by "External ID or `Id`".
    - The new describe has a closed fact list (`required`, `readonly`, `values`, `->`), so the model loses its way to find external-ID fields.
16. Pre-card permission checks. Med.
    - Request section 4.7 "Pre-Stage Validation": verify "the initiating user's `USER_MODE` create/update/upsert/delete and FLS permissions" before staging a card.
    - Prompt section 6.2 lists only unknown object or field, bad `where`, and too many rows.
    - So does test 8's permission failure arrive before the card or after approval? Unspecified.
17. The request's own text keeps naming replaced tools and behaviours, and the prompt changes only "tests" (lines 550-552). Med.
    - Acceptance scenarios 4, 5 and 6, and section 6.2.3: "`sf_get_record` with duplicate-name disambiguation", "clamped `LIMIT`", "hop-6 ceiling closure", "ending strictly with the Exposed CRM Tools Manifest", "`sf_composite_write`".
    - The duplicate-"Acme" disambiguation is now model behaviour (appendix B), so an Apex test on a mock cannot test it.
18. Section 3 item 1 of the request lists many facts and directives that the prompt only half-carries. Med-Low.
    - Facts: UTC, Org ID, instance, My Domain, active surface, UI theme, language, multi-currency.
    - The active surface can change within one conversation, but `<context>` (lines 386-389) has no slot for it.
    - The "proactive introspection directive" is missing from the directives carried into block 1 (lines 360-363).
19. Reset. Request section 2.1: Reset clears history "while keeping thread title, active profile, and settings intact". Line 487 says "starts a new conversation record". Ambiguous: a new record, or the same thread with fresh stored blocks? Med-Low.
20. The UI depends on replaced tools' names and outputs, and the prompt does not mention it. Low.
    - Request section 5: step labels ("Checking Opportunity fields...", "Querying open Opportunities..."), outcomes in the "Worked for" pill, and cards with "typed before/after field diffs ... ordered composite-step diffs".
    - The new result shapes (plain-text describe, `committed`/`matched`) differ from what these read today.

PART 4: CLAUDE API CLAIMS (reference folder present)

Checked and consistent with the reference:
- `disabled`/`budget_tokens` 400s, forced `tool_choice` 400s, omitting `thinking` gives adaptive thinking.
- The breakpoint on the last system block caches tools plus system ("A breakpoint on the last system block caches both tools and system together").
- Changing effort discards the cache.
- The binding of thinking blocks to system, tools and earlier messages.
- Both compaction rules (never mid tool round; strip thinking from kept turns, recorded).
- The model-switch rule.
- The usage sum.

21. `max_tokens` and `refusal` with a `tool_use` in the response (lines 448-451). Would build the wrong thing. High.
    - "Run no tool", combined with "send every assistant message back" (line 454), leaves an unpaired `tool_use`. The next request is then rejected.
    - model-migration.md: "to continue, pass the assistant turn back unchanged and append a new `user` message (with a `tool_result` for each `tool_use` in that turn)".
    - python/streaming.md: "a history missing the tool-result half of a continued turn is rejected by the API".
    - A refusal with empty `content` stored and sent back is also a problem.
    - The prompt does not say whether to store the turn, pair it with error results, or drop it.
22. "On a 400 ... do not retry" (line 465) leaves no way out of a thinking-binding 400. High-Med.
    - Every later turn resends the same history and fails the same way, so the conversation is permanently dead.
    - The reference's prescribed handling: "retry once with the beta header and `prefix_mismatch_behavior: "drop_block"`, and store that choice with the session"; or "strip the block the error names and every later `thinking` ... block".
23. The `temperature`, `top_p`, `top_k` claim (line 434, "rejected on this model") is stronger than the reference: "remove non-default `temperature` / `top_p` / `top_k` (on API version `2026-10-21`, remove them at any value)". Leaving them out is still right. Low.
24. Silent on something that matters for this UI: on Sonnet 5.5, "notes longer than a sentence or two come back as progress-update `thinking` blocks, empty under the default `display: "omitted"`". The model's text between tool calls disappears from the chat. Line 452 says only that a response can *begin* with one. Med-Low.
25. `<context>` versus tool results first. Med.
    - Line 382: "Every user turn starts with a text block of its own". But a user message that supersedes a pending card must carry the superseded `tool_result`s.
    - Line 458 itself says "`tool_result` blocks first, any text after them". The API requires tool results first in such a message. This rule is not in the bundled reference; it is general API knowledge.

PART 5: AS THE BUILDER

Would build the wrong thing:
26. Callout after DML (lines 459 and 344-347). Med-High; platform knowledge, not checked in an org.
    - "Run them in the order given": a response that holds a dry-run `sf_write` (DML, rolled back) followed by a Tooling or environment callout fails with "uncommitted work pending". As far as I know, a rollback to a savepoint does not lift that.
    - Request item 8 requires "scoping multi-callout turns strictly before any local DML".
    - The same applies when approved `sf_write` calls and approved admin-tool calls (Tooling, schema callouts) "run in the order the model gave them" in one transaction.
27. Governor limits the prompt does not guard. Med-High.
    - 100 SOQL per transaction. A 50-operation `sf_write` by `where` needs a count plus a select per operation, about 100 queries. Section 6.1's preview needs a count or record read per operation, and two such calls in one response (H3 ran 40 + 20) exceed the limit. A limit error cannot be caught, and here it also loses the stored model response. Only DML rows are guarded (lines 310-313).
    - Line 201, "Read an aggregate query as a plain list; its rows are groups and are few": aggregates other than COUNT count every aggregated row against the 50,000-row limit, which cannot be caught in a large org.
    - 120 seconds is the cumulative callout time per transaction (line 437). A long model call leaves no time for callout tools in the same step.
    - The Apex heap (6 MB) and request size bound a conversation sent as stored raw JSON long before 1M tokens, and no compaction threshold is tied to that.
28. Conflicting failure shapes for `BreezyBot*` refusals. Line 141 says it "fails in this shape [section 1] ... for every tool". Lines 251-252 say "Every failure of this tool [`sf_write`] uses this shape, not the one of section 1". High (the text conflicts).

Would have to ask:
29. Which product exists: 9 tools or 19 (item 11).
30. Reset semantics (19). What the card does for kept tools and admin tools within approve-all (lines 344-353).
31. How `sf_query` detects `BreezyBot*` without rewriting or "brittle regex", including subqueries, semi-joins and child relationships. Whether the `where` text of `sf_write` and the preview is checked at all.
32. Smaller guesses:
    - "up to five of the records by name" for objects with no Name field.
    - No size bound for the four tools' results (line 477 says size them, but gives no number).
    - Does a decline note start a new user turn for the 12-call cap?
    - Effort support per model "look it up" (line 440) with no documentation to hand.
    - Old conversations: continue or restart (line 562). Their system text was never stored, so the new stored blocks are a prefix change for them.

Tests in section 11 that cannot be written as described, or that would pass on a wrong build:
33. Nothing asserts that the first four `tools` equal appendix A or that system block 1 starts with appendix B. A reworded build passes every test, although lines 87-88 forbid rewording. High.
34. Test 17, "No time of day appears in `system`", passes with a date in block 2. Its equal-across-calls check can also pass with a clock in the system text if the calls happen within one second. Med.
35. Tests 17, 18, 20, 21, 22 and 23, and approval followed by the next step (9, 10, 15), describe several steps in sequence. In one Apex test method, the callout after stored DML fails even with mocks. They need seeded state, one step per method. Test 20 cannot literally run 12 calls. Med.
36. Test 18's "equal content" can be met by comparing parsed maps, which hides re-serialisation drift. The reference counts "`tool_use.input` bytes". Compare the stored text instead. Med-Low.
37. No test covers 21 (unpaired `tool_use` after `max_tokens` on the next request), the stored `refusal`, the `at_least` path, or bare `COUNT()`. Med.

THE THREE I WOULD FIX FIRST
1. Items 21 and 22: the `max_tokens`/`refusal` handling and the no-retry 400 rule. Each can leave a conversation permanently failing on every later turn.
2. Items 13 and 14: the request's compaction call and its overflow recovery against section 10 and the one-call-per-transaction rule. As written, the compaction the request keeps is likely to return 400s on Claude.
3. Items 26 and 27: callout/DML ordering and the SOQL, aggregate, callout-time and heap limits in the step transaction. They turn the measured 40-plus-20-operation cases into errors that cannot be caught.

WHAT SURPRISED ME
- The "four tools" were measured as five in 29 of 30 runs. The shipped list (14 tools for admins, with `sf_tooling_execute_apex`) was never run, and journal F7 shows the model prefers Apex when offered.
- The owner's table says the current request has one card per record, when its `sf_composite_write` already has one card per graph.
- The spec still says "59 runs" (line 13) after its own review corrected that figure.
- models.md lists Sonnet 4.5, the deployed default, as retired on Anthropic platforms. Old conversations on it may not continue at all.
