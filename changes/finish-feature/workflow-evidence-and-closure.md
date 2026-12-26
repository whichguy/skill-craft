---
bump: minor
---
Add fail-closed `scripts/evidence-diff.mjs` for revision-aware carryover checks (with post-land collapse, dirty-worktree, and base-ancestry guards), distinguish implementation-complete/published/verified/blocked states, stamp the loaded frontmatter version in Run Ledger headers, and warn (non-blocking) when `startingCheckout` is behind `targetRef` at completion.
