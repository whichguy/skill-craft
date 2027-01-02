---
bump: minor
---
Compact the Diagram Annotator canvas toolbar into a single-row icon bar (`Annotate`, `Pin`, `Region`, `Arrow`, `Ink`, `Snap`, `Readable size`, `Show resolved`, `Clear open` with badge, and pinned `Send feedback`) with `44px` touch targets and horizontal tool-group scrolling on narrow screens, add a contextual `Send now` / `Prepare now` button beside the status bar below the stage for non-scrolling inline embeds, hide the duplicate mobile frame badge when the frame dropdown is visible, and match `region` annotations when a node is fully contained or has at least 50% of its bounding-box area covered (preserving zero-area edges; reopening older drafts recomputes matches under this rule while downloaded packets remain immutable).
