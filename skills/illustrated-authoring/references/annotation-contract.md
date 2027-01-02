# Optional Annotation & Review Contract

Use this companion contract when a diagram or storyboard needs durable pinned feedback, a challenge, or an owner-approved edit. The [Codex Desktop inline preview](host-matrix.md#codex-desktop-inline-svg-preview) sends informal feedback with the same round, revision, frame, and source element IDs. Create the typed PNG-backed packet in the annotation workbench using the original storyboard.

## SVG authoring requirements
- Give every meaningful node and trust boundary a **stable `id`** and concise **`data-label`** (for example, `id="node-release-gate" data-label="Release Gate"`).
- Prefer explicit hex fills/strokes inside `<svg>` so client-side `XMLSerializer` → `<canvas>` exports preserve colors without external CSS variables.
- Put optional node rationale in `data-why`, `data-consequence`, and `data-dissent` so clicking a node surfaces why it exists, what breaks without it, and the sharpest trade-off.

## Feedback & revision discipline
- **Separate observation, challenge, and accepted edit:** an annotation or question is not an authorized change until the owner chooses a disposition.
- **Immutable review packets:** each challenge or feedback submission references an immutable snapshot (unique `packetId` + PNG + JSON) so later updates never rewrite earlier evidence.
- **Preserve held concerns:** after the owner approves a challenged pin, pass its ID in `resolvePins`. In Antigravity also pass the immutable hosted `resolvePacketId`. The server checks the packet’s round, revision and pin against the current draft before publishing the revised diagram. Preserve all other open pins, re-anchor them to moved node IDs, and flag removed frames or targets as orphaned.
- **Hand off unresolved choices:** present contrarian review options through your host's decision interface (for example, `question-cards`) rather than building a competing interview UI inside the diagram viewer.

## Choose a markup tool

Switch between **Browse** (inspect nodes without leaving a pin) and four markup tools in the frame toolbar: click a node, edge, or open space with **Pin** (default); drag with **Region** for a box around several elements, **Arrow** for a connection from source to target, or **Ink** for a freehand highlight. Finish the comment with the corresponding **Save** button. Press Escape to cancel a drawing or close an open menu.

Use the frame card header to switch frames (`‹`, dropdown, `›`; single-frame documents display the frame title), open the frame-local **Challenge ▾** menu (**With our context** for `forked`, **Fresh eyes** for `independent`), download **Save this frame as PNG**, or adjust view options under **⋯** (**Fit diagram to width** on by default, **Snap pins to node corners**, **Show resolved marks on canvas**, and desktop **Show sidebar**). The review queue opens on **This frame**. Choose **All frames** to inspect concerns elsewhere in the storyboard. **Clear open** lives in the comments header and removes open observations on the selected frame. **Undo** restores those observations while preserving later edits. For a misplaced pin, choose **Move** and select its new location. The packet keeps the original point in SVG coordinates as `origX` and `origY`.

| Kind | Packet fields | Behavior across revisions |
| --- | --- | --- |
| `pin` | Click point `x`, `y`; badge `pinX`, `pinY`; `targetId` and `targetLabel` | Reanchors to a moved node with the same ID. A removed target is marked orphaned. |
| `region` | `region: {x, y, w, h, enclosedIds, enclosedLabels}` | Keeps the rectangle and recomputes matching eligible nodes (`< 600` SVG units wide, ID `<= 120` chars, not `boundary-*`, up to 40 matches; measured on the first descendant `rect`/`ellipse`/`circle`/`polygon` or group bbox) that are fully contained or have at least 50% of their bounding-box area inside the rectangle (reopening older drafts recomputes matches under this rule; downloaded packets remain immutable). |
| `arrow` | `arrow: {x1, y1, x2, y2, fromId, fromLabel, toId, toLabel}` | Keeps both coordinates. A missing referenced endpoint is marked orphaned. An endpoint in open space uses `canvas`. |
| `ink` | `points: [[x, y], ...]`, simplified to 2–80 points | Keeps the original stroke coordinates. |

Earlier packets without `kind` open as point pins. Every current frame PNG shows the markup associated with that frame. For a removed frame, the workbench keeps the original frame ID and geometry and can link to an older packet that the reviewer opened or downloaded.

## Create and consume a review packet

1. Open [the standalone workbench](../assets/annotator.html) in a browser. Choose **Open local review file** and select an SVG, a storyboard document, or a saved review JSON. In Antigravity, `present_diagram` and `open_diagram_pane` can open the same source as an MCP App.
2. Select a frame and use one of the markup tools. Enter a specific observation and save it. Use the review footer directly beneath the diagram card (**Prepare feedback**, **Send feedback**, or **Finish & send to chat** when connected) to submit, or open **Save a copy ▾** for **Whole review (JSON)**, **Copy feedback prompt** (plain-text `action=feedback` prompt without rasterizing), or **Open snapshot panel** (screenshots, geometry JSON, and raw handoff text).
3. Attach the downloaded JSON to the review conversation or reopen it with **Open local review file** to inspect the evidence. Check its `schema`, `packetId`, `document.roundId`, `document.revision`, `focusFrameId`, `focusPinId`, annotations and frame PNGs. Preserve the file as received. Inline inspection, a note, and a challenge preserve the owner's edit decision.

Portable packets use `schema: "diagram-annotator-review/v1"`. Each snapshot records `packetId`, `createdAt`, `action` (`export`, `feedback`, `challenge_diagram` or `challenge_pin`), `route` (`independent` or `forked` for a challenge, otherwise `null`), `focusFrameId`, nullable `focusPinId`, `document`, `annotations`, `heldPinIds`, and `framePngs`. Each `framePngs` entry has `frameId` and a `pngDataUrl`. An annotation carries its kind, ID, source frame and target IDs, label, coordinates, comment, and status (`open`, `reviewing`, or `resolved`). The workbench marks a missing frame or target as orphaned and retains its original IDs.

When using the bridge, check the feedback against the current round, revision, draft and owner decision. Keep unassessed frames and uncertain holds open. A historical frame explains the previous design only. For hosted edits, supply the approved pins and packet **in the same publish call**. An intervening publish makes the packet stale. Never retry a conflict against a different pin or revision.

### Example. Resolve one approved pin

Suppose a `feedback` packet for round `release-gate`, revision `1` contains open pin `7` on `ship / node-release-gate`, asking to change “Release gate” to “CI release gate.” Pin `9` asks who owns retries and remains under review. Inspect the `ship` PNG and check both IDs against the source SVG. After the owner approves pin `7`'s label edit, update the visible SVG text and `data-label` while retaining `id="node-release-gate"`. Verify the revised SVG at the intended display width.

For standalone review, reopen the original packet, then open a storyboard JSON with the complete revised `frames`, `roundId: "release-gate"`, `revision: 2`, and `resolvePins: [7]`. For Antigravity, publish the revised frames with `present_diagram`, `resolvePins: [7]`, and `resolvePacketId` set to the hosted challenge’s packet ID. The equivalent bridge call adds `--resolve-packet-id <hosted-packet-id> --resolve-pin 7` to `publish` with the same `--data-dir` and `--round-id`. A dry run cannot verify the current hosted draft. Verify pin `7` is resolved and pin `9` retains its prior status and target. Export a new packet for revision `2` and keep the revision `1` packet for evidence. If the hosted draft or diagram revision conflicts with the challenge, reopen the current draft and re-challenge the intended pin before applying the edit.

### Explain a diagram reference

When an SVG label or story card mentions a requirement ID, source file or evidence record, look up the authoritative passage while authoring. Match the exact ID and confirm the cited version. Attach the reference to the element in its frame. Give the reader the source title, passage and location, plus a separate sentence explaining **why this source matters here**. For an approval gate, explain which action the rule permits and what must happen before that action. The same source may need a different explanation on a different node.

Prefer a revision-pinned link to the cited lines. For local-only material, provide a project-relative path, lines and a short excerpt the diagram’s readers may see. Check the document’s intended audience before including the excerpt in a portable packet. When the source is missing or ambiguous, mark it unresolved and give the author the identifier to check. Opening the pop-up should preserve the reader’s place and annotations.

Each storyboard frame can carry a `sourceRefs` array. Use a unique reference `id` and the exact SVG element `nodeId` in that frame. Include `label`, project-relative `path`, inclusive 1-based `startLine` and `endLine`, the short `excerpt`, and the node-specific `relevance`. An optional `href` opens the original HTTPS source. In a local-only diagram, the bundled passage and locator still work offline. Keep credentials and unrelated context out of the packet.

The Codex browser relay binds a review to its launching thread and storyboard source. Only **Finish & send to chat** submits a packet to the relay queue. A local **Challenge** on a relay (or on a hosted bridge with neither send nor context capability) reveals the exact immutable challenge snapshot in the export panel for manual download rather than posting through the relay queue. A queue acknowledgment records queue acceptance. Verify receipt in the originating chat and the disposition in the private plan separately. After a lost acknowledgment check the chat and packet receipt before retrying. Keep the live tab for unsent edits; a relaunched review restores the latest submitted packet for the same binding and flags an unconfirmed delivery. Use the new URL printed after a restart.
