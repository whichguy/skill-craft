---
bump: patch
---
Harden the bundled `diagram-annotator` MCP App and `annotator.html` workbench for parity with `question-cards`:
- Prevent cross-conversation round disclosure by making `open_diagram_pane({})` and `open_diagram_pane({"roundId": "da-standby"})` always return standby instead of scanning saved rounds on disk; require an explicit non-standby `roundId` for writes and loads.
- Align standalone `--data-dir` fallback with `plugin_data/skill-craft` (standalone invocations without `--data-dir` no longer read legacy `plugin_data/diagram-annotator`), create missing private storage directories level-by-level at `0o700`, and sync default `serverInfo.version` from `SKILL.md` frontmatter.
- Add `@media (pointer: coarse)` 44px touch targets with wrapped popover actions and viewport clamping, global `:focus-visible` outlines, `prefers-reduced-motion` handling, and dark-mode contrast fixes on highlight/code/story labels.
- Preserve semantic keyboard focus across pin/filmstrip rerenders without stealing external focus, bind `Escape` on `#popover` with `stopPropagation`, fix filtered-frame delete focus fallback, reject nested `<parsererror>` in malformed SVGs, gate exports while `loadingDraft` is active, and treat canceled host sends as failed so challenged pins remain `"open"`. (Note: independent `Fresh reviewer` new-chat routing remains deferred.)
