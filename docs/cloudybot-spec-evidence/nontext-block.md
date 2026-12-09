# Addition N1: Non-Text Content Reservation (CloudyBot request)

Owner's decision, given in the session "MCP tooling spec for Salesforce integration" on 2026-12-08 about 21:10:
"keeping in mind that at some point I want to support multimodal interfaces as well"; asked "Reserve the multimodal
data shape in both requests now?", he answered "Yes, reserve it". BreezyBot gets its paragraph from that session;
CloudyBot's goes in with this rewrite. Nothing is built or shown: only data shapes are fixed.

## N1-a. The block

Place it in new section 6.4 (old 4.3), directly after the `**Stop-Reason & Recovery Contract ...` paragraph, with one
empty line before and after. Insert exactly the lines between the markers (the markers are not part of it). Guard: no
line of the request contains `Non-Text Content Reservation` before, exactly one does after.

<<<N1
**Non-Text Content Reservation (Images, Documents, Voice; Shapes Only, No Feature in This Release)**: No attachment, image, document, or voice feature is in scope, and no composer control, tool, or setting for one is built or shown. Only the following shapes are fixed now, so that adding such features later needs no data migration and no change to stored threads or to the REST contract:
1. **Typed content blocks**: Every stored turn, every stored tool result, and every message and event of the REST contract (Section 5.1) holds an ordered list of typed content blocks (today a single `text` block), never one flattened string, so an `image` or `document` block can later sit beside `text` in a user turn or inside a `tool_result`.
2. **File references, never inline bytes**: A non-text block is stored as a reference to a file kept in Salesforce's own file storage, with its media type, byte size, and content hash, never as inline bytes in the conversation records.
3. **Bytes fixed before first use**: The bytes behind a reference are fixed before the first request that carries it (sized or downscaled then, never re-encoded afterwards), because a provider such as Claude ties an earlier turn's image or document to its exact bytes and rejects a later request in which they changed.
4. **Files arrive through a tool's result**: A record's file reaches the model only inside the `tool_result` of the tool that fetched it, never pasted into an earlier user turn.
5. **Summaries name their files**: A compaction summary names every referenced file it folds away.
6. **Voice stays at the interface**: Speech becomes text before the model and text becomes speech after it, so the model request never changes and a spoken message is an ordinary text turn in the bot's thread.
7. **Untrusted data and an administrator's setting**: Text found inside a file is untrusted data under the same instruction boundary as record text, and whether files may be sent to an external provider is an administrator's setting.

Proof in this release is one storage check: a stored tool result made of a `text` block and a file-reference block reads back and replays unchanged, in the same order.
N1>>>

Note for the numbered list: it follows the paragraph line directly (no empty line between the paragraph and item 1),
and one empty line separates item 7 from the "Proof" line, as shown.

## N1-b. Non-goals

In the `- **Explicit Non-Goals**:` bullet of `### Personas & Explicit Non-Goals`, insert after
`no MCP server that runs on a local machine; ` the clause:
`no attachment, image, document, or voice feature in this release (only the data shapes of Section 6.4 are reserved); `

## N1-c. Verification

In new 8.1 (old 9.1), add the storage check to the server-side (Apex) test tier's list, as a short clause where
storage/replay checks are listed: `a stored tool result made of a `text` block and a file-reference block reading
back and replaying unchanged in order`. If 8.1 has no natural place, leave 8.1 alone and say so (the block's own
"Proof" line is enough).

## N1-d. The test

In `test_case_loads_validates_and_renames_prefix_cleanly`, add `"Non-Text Content Reservation"` to the required
clauses. Do not touch `test_breezybot_case_catalog_and_prefix_isolation`: the other session adds its own line there.

## Checks specific to this addition
- The request's refused strings still do not occur (the platform's file object must not be named).
- No sentence of the block exceeds 1,000 characters.
