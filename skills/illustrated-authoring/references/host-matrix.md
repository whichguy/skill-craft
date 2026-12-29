# Host matrix — illustrated-authoring

`illustrated-authoring` is **prompt-only** (`kind: prompt-only`). Visual critic inspection and conceptual image generation depend on each host's available tools; when unavailable, report the unverified step honestly rather than claiming visual verification.

| Host | Prompt-only | Visual critic / browser | Image generation | Install |
| --- | --- | --- | --- | --- |
| Claude Code | Yes | Via configured browser/Playwright tool | Optional external/host tool | plugin, or symlink skill-dir for dev |
| Codex | Yes | Via configured browser/screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Grok Build | Yes | Via configured browser/screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Cursor | Yes | Via configured browser/screenshot tool | Optional host tool | plugin, or symlink skill-dir for dev |
| Antigravity | Yes | Built-in browser / artifact view | Built-in image generation | plugin |
| OpenCode | Yes | Via configured browser/screenshot tool | Optional host tool | symlink skill-dir |
| Hermes (opt-in) | Yes | Via configured tool if mounted | Optional host tool | materialized copy |
