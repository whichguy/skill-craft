---
bump: patch
---
For async or shared-checkout reviews, materialize an isolated read-only snapshot directory (capturing dirty and untracked inputs, omitting ignored files, rejecting escaping symlinks) as the reviewer's working directory instead of requiring shell-only git-show refs; expand fallback to cover nonzero exit, empty output, and timeout with recorded substitution.
