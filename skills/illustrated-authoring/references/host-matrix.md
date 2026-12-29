# Host matrix — illustrated-authoring

`illustrated-authoring` is **`kind: mixed`**. It combines portable authoring guidance with a local review workbench, a Codex Desktop Visualize fragment generator, and an Antigravity MCP App server. Visual inspection and conceptual image generation depend on the host. Report any check you could not perform.

| Host | Prompt workflow | Interactive annotator | Visual critic / browser | Image generation | Install |
| --- | --- | --- | --- | --- | --- |
| Claude Code | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Codex Desktop | Yes | Visualize for inline SVG inspection, standalone workbench for pins | Built-in browser or configured screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Codex CLI | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Grok Build | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Cursor | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Antigravity | Yes | **Default `diagram-annotator` MCP App** (`host-mcp.json`) | Built-in browser or artifact view | Built-in image generation | plugin |
| OpenCode | Yes | Standalone pin review | Configured browser or screenshot tool | Optional host tool | symlink skill-dir |
| Hermes (opt-in) | Yes | Standalone pin review | Configured tool if mounted | Optional host tool | materialized copy |

## Codex Desktop inline SVG preview

Load the installed Visualize skill when the conversation needs inline inspection. Resolve `SKILL_DIR` to this skill's folder and `THREAD_DIR` to the writable visualization directory for the current thread (or the fallback location allowed by Visualize).

```sh
python3 "$SKILL_DIR/scripts/render_codex_review.py" \
  --thread-dir "$THREAD_DIR" --name release-gate-review \
  /absolute/path/to/release-gate.svg
```

Pass a `.json` storyboard instead to inspect several frames. Use `{"roundId":"release-gate","revision":1,"frames":[{"id":"ship","label":"Ship","caption":"The release gate checks CI.","svg":"<svg …>…</svg>"}]}`, with complete SVG markup in each `svg` field. The renderer accepts one to eight frames, keeps the source files intact, and rejects duplicate frame or element IDs. Use `id` and `data-label` together for selectable elements. Optional `data-why`, `data-consequence` and `data-dissent` appear on selection.

Use self-contained passive SVG with a positive `viewBox`, explicit presentation attributes, and local references to IDs in the same frame. Scripts, CSS stylesheets or `style` attributes, event handlers, linked assets, animation, foreign markup and embedded images are rejected. If an SVG needs features outside this subset, retain its source and show a safely rendered PNG with frame labels. Use the [portable workbench](annotation-contract.md) when you need pins and a PNG/JSON review packet.

Run the installed Visualize renderer's `--check` and inspect the result with the available rendering tool. Return the printed Visualize reference on its own line in the same final response. In Desktop, switch **Frame** for a storyboard and choose **Element** or click a labeled shape. Verify the selected frame ID, source element ID and details in both narrow and wide layouts. Report browser preview and Desktop inline checks separately. A successful fragment check verifies the fragment only. For sessions without Visualize, deliver the editable source and PNG preview and use the standalone workbench for pin review.
