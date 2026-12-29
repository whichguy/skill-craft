# Host matrix — illustrated-authoring

`illustrated-authoring` is **`kind: mixed`**: portable prompt-first guidance across all hosts, plus the bundled Antigravity-only **`diagram-annotator`** MCP App server (`host-mcp.json`, default split-narrative interactive workbench with `present_diagram` / `open_diagram_pane`). Visual critic inspection and conceptual image generation depend on each host's available tools; when unavailable, report the unverified step honestly rather than claiming visual verification.

| Host | Prompt workflow | Interactive annotator | Visual critic / browser | Image generation | Install |
| --- | --- | --- | --- | --- | --- |
| Claude Code | Yes | Portable `annotation-contract.md` (no bundled MCP server) | Via configured browser/Playwright tool | Optional external/host tool | plugin, or symlink skill-dir for dev |
| Codex | Yes | Portable `annotation-contract.md` (no bundled MCP server) | Via configured browser/screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Grok Build | Yes | Portable `annotation-contract.md` (no bundled MCP server) | Via configured browser/screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Cursor | Yes | Portable `annotation-contract.md` (no bundled MCP server) | Via configured browser/screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Antigravity | Yes | **Default `diagram-annotator` MCP App** (`host-mcp.json`) | Built-in browser / artifact view | Built-in image generation | plugin |
| OpenCode | Yes | Portable `annotation-contract.md` (no bundled MCP server) | Via configured browser/screenshot tool | Optional host tool | symlink skill-dir |
| Hermes (opt-in) | Yes | Portable `annotation-contract.md` (no bundled MCP server) | Via configured tool if mounted | Optional host tool | materialized copy |
