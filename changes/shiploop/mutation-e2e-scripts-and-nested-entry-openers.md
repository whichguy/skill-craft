---
bump: patch
---
Exclude executed `e2e`/`smoke` scripts (including wrapper-prefixed commands like
`env`/`timeout`/`nohup`) from `shiploop_mutation` product files while keeping
app entrypoints in scope, and share stacked Markdown entry-start openers across
both `_ENTRY_START` and `_entry_start_pattern`.
