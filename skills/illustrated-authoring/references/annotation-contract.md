# Optional Annotation & Review Contract

Use this companion contract only when a diagram or multi-frame storyboard is reviewed through an interactive pin-based annotator (for example, an MCP App side pane). Keep the core `illustrated-authoring` skill portable and prompt-only.

## SVG authoring requirements
- Give every meaningful node and trust boundary a **stable `id`** and concise **`data-label`** (for example, `id="node-release-gate" data-label="Release Gate"`).
- Prefer explicit hex fills/strokes inside `<svg>` so client-side `XMLSerializer` → `<canvas>` exports preserve colors without external CSS variables.
- Put optional node rationale in `data-why`, `data-consequence`, and `data-dissent` so clicking a node surfaces why it exists, what breaks without it, and the sharpest trade-off.

## Feedback & revision discipline
- **Separate observation, challenge, and accepted edit:** an annotation or question is not an authorized change until the owner chooses a disposition.
- **Immutable review packets:** each challenge or feedback submission references an immutable snapshot (unique `packetId` + PNG + JSON) so later updates never rewrite earlier evidence.
- **Preserve held concerns:** when patching one challenged pin, pass `resolvePins: [<id>]` and keep all other open pins intact (re-anchored to moved node IDs; flag removed frames/targets as orphaned with a dashed ring and `orphan` label rather than dropping them silently).
- **Markup geometry types (backward-compatible; `kind` defaults to `"pin"`):**
  - `pin`: point click `(x, y)` + corner-snapped badge `(pinX, pinY)` + `targetId` / `targetLabel`.
  - `region`: rectangular selection `region: {x, y, w, h, enclosedIds, enclosedLabels}` (full bounding-box containment, recomputed on revision reconciliation).
  - `arrow`: directional connector `arrow: {x1, y1, x2, y2, fromId, fromLabel, toId, toLabel}` (retains original coordinates; flagged `orphan` if a referenced non-`canvas` endpoint node is removed).
  - `ink`: simplified freehand highlight `points: [[x, y], ...]` (2–80 finite points), baked onto the 2× PNG.
- **Hand off unresolved choices:** present contrarian review options through your host's decision interface (for example, `question-cards`) rather than building a competing interview UI inside the diagram viewer.
