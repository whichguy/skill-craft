# Optional Annotation & Review Contract

Use this companion contract only when a diagram or multi-frame storyboard is reviewed through an interactive pin-based annotator (for example, an MCP App side pane). Keep the core `illustrated-authoring` skill portable and prompt-only.

## SVG authoring requirements
- Give every meaningful node and trust boundary a **stable `id`** and concise **`data-label`** (for example, `id="node-release-gate" data-label="Release Gate"`).
- Prefer explicit hex fills/strokes inside `<svg>` so client-side `XMLSerializer` → `<canvas>` exports preserve colors without external CSS variables.
- Put optional node rationale in `data-why`, `data-consequence`, and `data-dissent` so clicking a node surfaces why it exists, what breaks without it, and the sharpest trade-off.

## Feedback & revision discipline
- **Separate observation, challenge, and accepted edit:** an annotation or question is not an authorized change until the owner chooses a disposition.
- **Immutable review packets:** each challenge or feedback submission references an immutable snapshot (unique `packetId` + PNG + JSON) so later updates never rewrite earlier evidence.
- **Preserve held concerns:** when patching one challenged pin, pass `resolvePins: [<id>]` and keep all other open pins intact (re-anchored to moved node IDs; flag removed frames/targets as orphaned rather than dropping them silently).
- **Hand off unresolved choices:** present contrarian review options through your host's decision interface (for example, `question-cards`) rather than building a competing interview UI inside the diagram viewer.
