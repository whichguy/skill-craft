# Optional Annotation & Review Contract

Use this companion contract when a diagram or storyboard needs pinned feedback, a challenge, or an owner-approved edit. The [Codex Desktop inline preview](host-matrix.md#codex-desktop-inline-svg-preview) uses the same semantic IDs for inspection. Create the typed evidence packet in the annotation workbench.

## SVG authoring requirements
- Give every meaningful node and trust boundary a **stable `id`** and concise **`data-label`** (for example, `id="node-release-gate" data-label="Release Gate"`).
- Prefer explicit hex fills/strokes inside `<svg>` so client-side `XMLSerializer` → `<canvas>` exports preserve colors without external CSS variables.
- Put optional node rationale in `data-why`, `data-consequence`, and `data-dissent` so clicking a node surfaces why it exists, what breaks without it, and the sharpest trade-off.

## Feedback & revision discipline
- **Separate observation, challenge, and accepted edit:** an annotation or question is not an authorized change until the owner chooses a disposition.
- **Immutable review packets:** each challenge or feedback submission references an immutable snapshot (unique `packetId` + PNG + JSON) so later updates never rewrite earlier evidence.
- **Preserve held concerns:** when patching one challenged pin, pass `resolvePins: [<id>]` and keep all other open pins intact (re-anchored to moved node IDs; flag removed frames/targets as orphaned rather than dropping them silently).
- **Hand off unresolved choices:** present contrarian review options through your host's decision interface (for example, `question-cards`) rather than building a competing interview UI inside the diagram viewer.

## Create and consume a review packet

1. Open [the standalone workbench](../assets/annotator.html) in a browser. Choose **Open local review file** and select an SVG, a storyboard document, or a saved review JSON. In Antigravity, `present_diagram` and `open_diagram_pane` can open the same source as an MCP App.
2. Select a frame and click the relevant shape. Enter a specific observation and choose **Save pin**. Choose **Prepare feedback** in the standalone workbench, then **Download review JSON**. The PNG for each frame is included in the JSON and can also be downloaded from the review export panel.
3. Attach the downloaded JSON to the review conversation or reopen it with **Open local review file** to inspect the evidence. Check its `schema`, `packetId`, `document.roundId`, `document.revision`, `focusFrameId`, `focusPinId`, annotations and frame PNGs. Preserve the file as received. Inline inspection, a note, and a challenge preserve the owner's edit decision.

Portable packets use `schema: "diagram-annotator-review/v1"`. Each snapshot records `packetId`, `createdAt`, `action` (`export`, `feedback`, `challenge_diagram` or `challenge_pin`), `route` (`independent` or `forked` for a challenge, otherwise `null`), `focusFrameId`, nullable `focusPinId`, `document`, `annotations`, `heldPinIds`, and `framePngs`. Each `framePngs` entry has `frameId` and a `pngDataUrl`. A pin carries its ID, source frame and target IDs, label, coordinates, comment, and status (`open`, `reviewing`, or `resolved`). The workbench marks a missing frame or target as orphaned and retains its original IDs.

### Example. Resolve one approved pin

Suppose a `feedback` packet for round `release-gate`, revision `1` contains open pin `7` on `ship / node-release-gate`, asking to change “Release gate” to “CI release gate.” Pin `9` asks who owns retries and remains under review. Inspect the `ship` PNG and check both IDs against the source SVG. After the owner approves pin `7`'s label edit, update the visible SVG text and `data-label` while retaining `id="node-release-gate"`. Verify the revised SVG at the intended display width.

For standalone review, reopen the original packet, then open a storyboard JSON with the complete revised `frames`, `roundId: "release-gate"`, `revision: 2`, and `resolvePins: [7]`. For Antigravity, publish the revised frame with `present_diagram` and `resolvePins: [7]`. Verify pin `7` is resolved and pin `9` retains its prior status and target. Export a new packet for revision `2` and keep the revision `1` packet for evidence. If the source revision has changed since the packet, reconcile against the current revision before applying the approved edit.
