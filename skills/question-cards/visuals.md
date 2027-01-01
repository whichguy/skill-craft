# Show the choice in context

First resolve settled issues. For an unresolved visual choice, use the smallest current, authorized screenshot or storyboard that shows the difference. Put the question first, then the preview by each choice. Use shared frames for a common baseline or ordered flow. Include the relevant refusal or recovery state. Name options consistently across revisions, balance their costs and explain the recommendation visibly. A preview never performs the action it depicts.

## Prepare a manual round

Check permission to capture, show and share separately. Strip private details and metadata. Use immutable PNG or JPEG files. Rasterize permitted diagrams first. Never fetch remote art from a card. In a schema 2 decision row set `handling` to `ask`, set `brief.autoSubmit` to false and add this `visual` object to the usual metadata. Keep the comparison, weights and controlling source.

```json
{"id":"calendar-timing","revision":"r3","frames":[
  {"option":0,"path":"use.jpg","alt":"A private request offers Connect and Save draft","caption":"Ask at first use. Declining keeps the draft."},
  {"option":1,"path":"setup.jpg","alt":"Setup offers Connect now and Not now","caption":"Offer setup early. Skipping keeps chat available."}
]}
```

Use unique decision IDs. Use zero-based option positions in this specific ordering or `null` for shared frames. Cover every option if any receives its own frame. Up to 12 distinct frames per question, 512 KiB decoded per round. Keep the whole fragment and review source below 1 MB. Split unrelated decisions when needed. Keep visual asks independent of unrelated work.

Only the local helper reads paths. From the approved directory, use a private file and the absolute skill path. Never copy image bytes into prompts, replies or logs.

```sh
umask 077
python3 "$SKILL_DIR/scripts/attach.py" < local.json > prepared.json &&
python3 "$SKILL_DIR/scripts/route.py" "$THREAD_DIR/choice-r3.html" < prepared.json
```

Use the second command only for ordinary Codex cards. For other adapters use their [host route](hosts.md). The helper replaces each path with `src` (PNG or JPEG base64 data URI) and `sha256` (lowercase digest of the bytes). When a host can pass the prepared JSON directly, supply those fields in the original question metadata. Otherwise show the approved frames immediately before the existing manual answer control. Never read arbitrary paths from a received payload. If display fails, disclose the gap and hold the affected decision. Honor explicit text requests and preserve pending answers. A decoded image does not prove the owner saw or approved it.

## Active or uncertain Codex Goal

Use [live input](hosts.md#live-codex-goal) exclusively. Run `route.py --live-goal` on the prepared JSON. For per-decision records place prepared rows in their matching records before routing. A visual hold has no native request. Present the exact approved frames with stable names, captions and the required comparison in commentary, using a supported image surface. Verify image availability and digest against the packet. If unsupported or uncertain, hold this question. Never use a queued Finish as a substitute.

Only after display, repeat on the same input with `--live-goal --shown "$visualFingerprint"`. This is the coordinator's attestation, not automatic detection. Save the final round and bindings privately. Send only the single native request. On return recheck the exact frame digests, revision, option mapping, question, recipient and decision authority. Preserve the original answer on mismatch and reconcile applicability before acting. Do not automatically resend.

## Review and recovery

Inspect full size without selecting. A visual answer requires a pick or written draft and manual confirmation. Clear a choice to defer it. A failed image blocks confirmation. Recover the same source before restoring a draft. Do not retry uncertain delivery. Use the [review process](review.md) on the original version. Blind review packets omit the artwork. For an authorized visual critique supply permitted frames separately and verify which ones the reviewer received. A revised image requires a new comparison and round. Never migrate selections, drafts or annotations by letter.
