---
bump: minor
---
Redesigned Diagram Annotator into the Frame Card workbench with inline feedback directly beneath the diagram, fixed feedback prompt copying, distinct mobile icons, and automated browser CI:

- **Inline footer placement (no sticky overlap):** moved status, **Save a copy**, and **Send feedback** / **Prepare feedback** directly below the Frame Card so they stay reachable in non-scrolling inline embeds without covering thumbnails or `Key concern`.
- **Frame-local controls & clearer toolbar:** navigation (`‹`, frame selector, `›`), **Challenge ▾** (`With our context` / `Fresh eyes`, label kept visible on mobile), one-click **Save this frame as PNG** (`⤓`), **`⋯`** display options (`Fit diagram to width`, `Snap pins to node corners`, `Show resolved marks on canvas`, desktop `Show sidebar`), and a 5-icon **Browse | Pin | Region | Arrow | Ink** dock.
- **Honest "Copy feedback prompt" & simpler Save menu:** emits a real `action=feedback` prompt with pins and instructions without rasterizing; trimmed **Save a copy** to 3 non-duplicate items (**Whole review (JSON)**, **Copy feedback prompt**, **Open snapshot panel**) with a distinct export-box icon on mobile; wired host `ui/download-file` when supported with honest fallback status text.
- **Majority-overlap (`>= 50%`) region matching & relay fixes:** region boxes tag eligible nodes covered by at least half their area (preserving zero-area edges), preserve legacy relay migration cache keys, keep `44×44` mobile touch targets, restore focus safely, harden dark-mode contrast, and clean up dead code and regex-based alert detection.
- **Automated CI:** added `.github/workflows/annotator-browser.yml` to run `test/diagram-annotator-browser.mjs` on annotator changes.
