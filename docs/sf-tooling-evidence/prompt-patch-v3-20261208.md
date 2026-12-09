# Prompt patch v3: the shape for images, documents and voice is reserved in BreezyBot (2026-12-08)

> **Superseded at 21:45 the same evening. Do not apply this patch again.** Commit
> `469e3a2ba1dcd59e0fe67655695ea6f02f2d3816` replaced the paragraph below, in both requests, with a built
> image feature ("Multimodal Image Interchange"), and replaced the test phrase. The paragraph's first sentence
> forbids that feature, so putting it back would make the request contradict itself. The line of operation
> P3-2 is no longer written in the form the script requires, so
> `test/experiments/sf_tooling/apply_prompt_patch_v3.py` refuses to run against this file. The rest is kept as
> the record of what stood on main from 21:28 to 21:45. See the journal section "The reservation was replaced by
> a built image feature 17 minutes later".

The owner, about 21:10: "keeping in mind that at some point I want to support multimodal interfaces as well."
Asked "Reserve the multimodal data shape in both requests now?", he answered: "Yes, reserve it".

This patch touches only the `breezybot` case of `test/shiploop_e2e/cases.json` and the breezybot method of
`test/shiploop-e2e-cloudybot.test.py`. The `cloudybot` prompt is being rewritten on another branch by the
session that holds it; the same paragraph was sent to that session to place in its rewrite.

The operations are written so that a script can apply them again on a later version of the prompt: each finds
its place by text, not by line number, and does nothing when its text is already there.

## Operation P3-1: one paragraph after the stop-reason paragraph (breezybot prompt)

Split the prompt on "\n". Find the one line that starts with `**Stop-Reason & Recovery Contract`. Insert after
it an empty line and then the single line between the markers below (the markers are not part of it).

Guards: exactly one line starts with `**Stop-Reason & Recovery Contract`; the line after it is empty; no line
of the prompt contains `Non-Text Content Reservation` before the operation, and exactly one does after it.

<<<P3-1
**Non-Text Content Reservation (Images, Documents, Voice; Shapes Only, No Feature in This Release)**: No attachment, image, document, or voice feature is in scope, and no composer control, tool, or setting for one is built or shown. Only these shapes are fixed now, so that adding such features later needs no data migration and no change to stored conversations: (1) every stored turn and every stored tool result holds an ordered list of typed content blocks (today a single `text` block), never one flattened string, so an `image` or `document` block can later sit beside `text` in a user turn or inside a `tool_result`; (2) a non-text block is stored as a reference to a file kept in Salesforce's own file storage, with its media type, byte size, and content hash, never as inline bytes in the conversation records; (3) the bytes behind a reference are fixed before the first request that carries it (sized or downscaled then, never re-encoded afterwards), because Claude ties an earlier turn's image or document to its exact bytes and rejects a later request in which they changed; (4) a record's file reaches the model only inside the `tool_result` of the tool that fetched it, never pasted into an earlier user turn; (5) a compaction summary names every referenced file it folds away; (6) voice stays at the interface (speech to text before the model, text to speech after it) and never changes the model request; and (7) text found inside a file is untrusted data under the same instruction boundary as record text, and whether files may be sent to an external provider is an administrator's setting. Proof in this release is one storage check: a stored tool result made of a `text` block and a file-reference block reads back and replays unchanged, in the same order.
P3-1>>>

## Operation P3-2: one required phrase (the test)

In `test/shiploop-e2e-cloudybot.test.py`, inside the method
`test_breezybot_case_catalog_and_prefix_isolation` only, find the line that holds the string
`"Run one SOQL query and get the rows back.",` and add after it a line with the same indentation:

    (superseded, see the note at the top; the line was) "Non-Text Content Reservation",

Guards: that string line occurs exactly once inside that method (it also occurs in another method, which is
not touched); the new phrase is not yet in that method.

## Why each sentence is there

| Sentence | Source |
|---|---|
| (1) lists of content blocks | the Claude Messages API carries a turn and a tool result as a list of typed blocks; a text-only store has to be migrated to hold an image |
| (2) a reference, no inline bytes | the whole conversation is sent again on every call; Apex allows a callout request of 6 MB synchronous and 12 MB asynchronous, counted toward the heap (Apex Developer Guide, "Execution Governors and Limits", read 2026-12-08) |
| (3) bytes fixed before first use | the Claude API reference bundled with the Claude Code app (`shared/model-migration.md`): an image or document in an earlier turn is bound by its bytes; send a file reference or base64 from the first request. `shared/preserved-thinking-migration.md`: size images at ingestion, never afterwards |
| (4) files through a tool's result | same file: old tool results can be cleared on the provider's side; an image in a plain user turn cannot be pruned without an edit |
| (5) summary names the files | follows from (2) and from compaction working on a plain-text transcript |
| (6) voice at the interface | that reference lists image and PDF input and no audio input |
| (7) data, and an administrator's setting | the instruction boundary the request already has for record text; the owner has not decided a default |

Not from a run: no run of this experiment sent an image, a document or audio. The request text forbids the
platform's file object by name (the test's list of forbidden strings), so the paragraph says "Salesforce's own
file storage".

## Platform differences found while writing it

- The upload-once Files API is listed for the Claude API and for the Claude Platform on AWS, and as missing on
  Amazon Bedrock and Google Vertex (`shared/platform-availability.md`). PDF input is listed on all of them.
- The Apex Developer Guide page read on 2026-12-08 gives a total heap of 10 MB synchronous and 25 MB
  asynchronous; the guide entry therefore states the callout size limit and no heap figure.
