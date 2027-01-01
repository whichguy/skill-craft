---
bump: patch
---
For async or shared-checkout reviews where files may change in flight, freeze the mutable review subject outside the editable tree and pass revision-pinned repository references instead of pasting whole files; keep live paths for idle synchronous worktrees.
